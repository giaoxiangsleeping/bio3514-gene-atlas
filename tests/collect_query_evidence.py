"""Collect reproducible read-only SQL results and two real query plans from the isolated test database."""
import gzip
import json
import os
import platform
from collections import Counter
from pathlib import Path
import psycopg

root=Path(__file__).resolve().parents[1]
with gzip.open(root/'data/snapshot.json.gz','rt',encoding='utf-8') as stream:
    snapshot=json.load(stream)
positive=[a for a in snapshot['annotations'] if 'NOT' not in a['qualifier'].split('|')]
go_proteins={a['geneProductId'] for a in positive if a['goId']=='GO:0005515'}
other_proteins={a['geneProductId'] for a in positive if a['goId']=='GO:0005634'}
with_positive={a['geneProductId'] for a in positive}
evidence=sorted(Counter(a['goEvidence'] for a in positive).items())
queries=[
 ('基因数量','SELECT count(*) FROM gene',[(200,)]),
 ('蛋白数量','SELECT count(*) FROM protein',[(200,)]),
 ('基因蛋白映射','SELECT count(*) FROM gene_protein',[(200,)]),
 ('注释行数','SELECT count(*) FROM annotation',[(768,)]),
 ('正向注释','SELECT count(*) FROM annotation WHERE NOT is_not',[(764,)]),
 ('否定注释','SELECT count(*) FROM annotation WHERE is_not',[(4,)]),
 ('GO 术语数量','SELECT count(*) FROM go_term',[(229,)]),
 ('NUDT4B 基因','SELECT count(*) FROM gene WHERE symbol = \'NUDT4B\'',[(1,)]),
 ('GO:0005515 蛋白去重数',"SELECT count(DISTINCT protein_accession) FROM annotation WHERE go_id='GO:0005515' AND NOT is_not",[(len(go_proteins),)]),
 ('按类别汇总',"SELECT t.aspect,count(*) FROM annotation a JOIN go_term_version t ON (t.go_id,t.ontology_version)=(a.go_id,a.ontology_version) WHERE NOT a.is_not GROUP BY t.aspect ORDER BY t.aspect",None),
 ('缺少 GO:0005515 正向注释',"SELECT count(*) FROM protein p WHERE NOT EXISTS (SELECT 1 FROM annotation a WHERE a.protein_accession=p.accession AND a.go_id='GO:0005515' AND NOT a.is_not)",[(200-len(go_proteins),)]),
 ('NUDT4B 对应的蛋白',"SELECT p.accession FROM gene g JOIN gene_protein gp ON gp.gene_id=g.id JOIN protein p ON p.accession=gp.protein_accession WHERE g.symbol='NUDT4B' ORDER BY p.accession",[('A0A024RBG1',)]),
 ('通过别名找到 NUDT4B',"SELECT count(DISTINCT g.id) FROM gene g JOIN gene_alias ga ON ga.gene_id=g.id WHERE ga.alias='NUDT4B'",[(1,)]),
 ('NUDT4B 蛋白全部证据数',"SELECT count(*) FROM annotation WHERE protein_accession='A0A024RBG1'",[(sum(a['geneProductId']=='UniProtKB:A0A024RBG1' for a in snapshot['annotations']),)]),
 ('同时具有两个 GO 术语的蛋白数',"SELECT count(*) FROM (SELECT protein_accession FROM annotation WHERE go_id IN ('GO:0005515','GO:0005634') AND NOT is_not GROUP BY protein_accession HAVING count(DISTINCT go_id)=2) q",[(len(go_proteins & other_proteins),)]),
 ('按证据代码统计',"SELECT evidence_code,count(*) FROM annotation WHERE NOT is_not GROUP BY evidence_code ORDER BY evidence_code",evidence),
 ('没有正向注释的蛋白',"SELECT count(*) FROM protein p WHERE NOT EXISTS (SELECT 1 FROM annotation a WHERE a.protein_accession=p.accession AND NOT a.is_not)",[(200-len(with_positive),)]),
]
sets={
 '交集':"SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-A') INTERSECT SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-B') ORDER BY gene_id",
 '并集':"SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-A') UNION SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-B') ORDER BY gene_id",
 'A 差 B':"SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-A') EXCEPT SELECT gene_id FROM gene_set_member WHERE set_id=(SELECT id FROM gene_set WHERE name='fixture-B') ORDER BY gene_id",
}
lines=['# 原生查询、集合核对与执行计划','',
       '以下由 tests/run_isolated_suite.py 在临时 PostgreSQL 容器中使用旧快照采集。数据规模：200 个基因、200 个蛋白、768 条注释；查询前执行 ANALYZE。测试集合为单独插入的模拟数据，不进入真实生物数据统计。',
       f'测试主机：{platform.system()} {platform.release()}；CPU 逻辑核数：{os.cpu_count()}。执行计划及耗时仅代表该次运行，不能外推到大规模数据。','']
with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    conn.execute('ANALYZE')
    version=conn.execute('SHOW server_version').fetchone()[0]
    lines.extend([f'PostgreSQL 版本：{version}。','', '## 业务查询与结果',''])
    for index,(label,query,expected) in enumerate(queries,1):
        result=conn.execute(query).fetchall()
        if expected is not None: assert result==expected,(label,result,expected)
        else: assert sum(row[1] for row in result)==764
        lines.extend([f'### {index}. {label}','',f'```sql\n{query}\n```','',f'实际结果：`{result}`。',''])
    ids=[row[0] for row in conn.execute('SELECT id FROM gene ORDER BY id LIMIT 3').fetchall()]
    expected_sets={'交集':[(ids[1],)],'并集':[(x,) for x in ids],'A 差 B':[(ids[0],)]}
    lines.extend(['## 三个集合运算的手工核对','',f'模拟集合 A = {{{ids[0]}, {ids[1]}}}，B = {{{ids[1]}, {ids[2]}}}。按定义，A ∩ B = {{{ids[1]}}}，A ∪ B = {{{ids[0]}, {ids[1]}, {ids[2]}}}，A − B = {{{ids[0]}}}。成员是数据库内部 gene_id，不是 NCBI Gene ID。',''])
    for label,query in sets.items():
        actual=conn.execute(query).fetchall();assert actual==expected_sets[label],(label,actual)
        lines.extend([f'### {label}','',f'```sql\n{query}\n```','',f'预期 = 实际：`{actual}`。',''])
    lines.extend(['## 两个访问模式的实际执行计划','',
                  '使用 `EXPLAIN (ANALYZE, BUFFERS)`，每条执行一次，含真实执行；本实验不强制使用索引，不将单次耗时作为性能对比结论。',''])
    for label,query in [('基因名称包含检索',"SELECT id FROM gene WHERE symbol ILIKE '%NUDT4B%' ORDER BY id LIMIT 20"),
                        ('GO 正向注释蛋白去重',"SELECT DISTINCT protein_accession FROM annotation WHERE go_id='GO:0005515' AND NOT is_not ORDER BY protein_accession")]:
        plan='\n'.join(row[0] for row in conn.execute('EXPLAIN (ANALYZE, BUFFERS) '+query))
        lines.extend([f'### {label}','',f'```sql\n{query}\n```','',f'```text\n{plan}\n```',''])
lines.extend(['小样本下优化器可能选择顺序扫描；包含式 ILIKE 通常不能直接利用普通 B-tree 前缀索引。若未来扩大数据，应在保持相同语义与数据规模的条件下评估适合的索引、写入成本和多次测量。',''])
(root/'docs/查询与性能记录.md').write_text('\n'.join(lines),encoding='utf-8')
print(f'Collected {len(queries)} query results, three set comparisons and two query plans.',flush=True)
