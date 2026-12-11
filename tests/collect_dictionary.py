"""Export the actual initialized PostgreSQL schema as a reviewable data dictionary."""
import os
from pathlib import Path
import psycopg

root=Path(__file__).resolve().parents[1]
meaning={'taxon_id':'NCBI 物种分类 ID','scientific_name':'物种学名','id':'数据库内部代理 ID',
 'namespace':'基因标识命名空间','external_id':'来源系统标识；注释表中为 QuickGO 注释 ID',
 'species_id':'物种分类 ID，外键','symbol':'基因符号；NULL 表示未知或未提供','gene_id':'内部基因 ID，外键',
 'alias':'基因别名，同名可以属于不同基因','accession':'UniProtKB 蛋白标识，或审计中被排除的 accession',
 'name':'对象名称（含来源、术语、蛋白或集合名称）；可空蛋白名的 NULL 表示未提供',
 'url':'来源网址','source_id':'来源外键','retrieved_at':'数据获取时间，带时区',
 'release':'来源版本；NULL 表示未记录','sha256':'压缩快照文件 SHA-256 摘要','status':'导入批次状态',
 'input_count':'导入输入记录数','inserted_count':'插入记录数','duplicate_count':'重复记录计数',
 'rejected_count':'拒绝记录计数','updated_count':'更新记录计数','protein_accession':'UniProtKB accession 外键',
 'batch_id':'导入批次外键','go_id':'GO 术语标识','ontology_version':'术语版本；当前以快照摘要标识',
 'aspect':'GO 类别','qualifier':'注释关系限定词','is_not':'限定词中的否定标记','evidence_code':'GO 证据代码',
 'reference':'注释参考来源标识','assigned_by':'注释提供方','annotation_date':'注释日期；NULL 为未提供',
 'username':'账户名','password_hash':'密码哈希','role':'账户角色','owner_id':'集合所有者外键',
 'version':'集合乐观并发版本号','created_at':'集合创建时间，带时区','set_id':'集合外键',
 'added_at':'成员添加时间，带时区','source_identifier':'被拒绝的来源 ID；NULL 表示未提供',
 'reason':'拒绝或排除的原因','mapping_audit_status':'筛选审计状态','candidates_returned':'返回候选数，NULL 表示未记录或不适用',
 'candidates_examined':'已检查候选数，NULL 表示未记录或不适用',
 'candidates_unexamined':'未检查候选数，NULL 表示未记录或不适用','mapping_query':'筛选查询；NULL 表示未记录或不适用',
 'details':'映射审计或集合历史详情，JSON 对象','action':'集合维护操作类型',
 'snapshot_name':'导入失败的快照文件名，不保存本机目录','error_type':'异常类别','occurred_at':'导入失败记录时间，带时区'}
tables={'species':'物种','gene':'基因','gene_alias':'基因别名','protein':'蛋白','source':'数据来源',
        'import_batch':'导入批次','gene_protein':'基因蛋白批次映射','go_term':'GO 标识',
        'go_term_version':'GO 术语版本','annotation':'带证据的注释','app_user':'本地用户',
        'gene_set':'用户候选集合','gene_set_member':'集合成员','import_rejection':'导入拒绝项',
        'import_unmapped':'已检查但不满足映射规则的项','gene_set_history':'集合操作历史；set_id 不设外键以保留删除记录',
        'import_failure':'导入回滚后单独记录的失败原因'}
lines=['# 数据字典、约束和索引清单','',
       '根据 database/001_schema.sql 至 004_import_failure.sql 在隔离数据库中实际初始化后的结构提取。数值计数为条数，不涉及物理单位；时间字段使用数据库时间类型。基因与蛋白数据来自 UniProt，GO 注释来自 QuickGO，集合与账户由本地应用维护。NULL 的含义见各字段说明；无 NULL 的字段由数据库或应用约束。','']
with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    columns=conn.execute("""SELECT table_name,column_name,data_type,is_nullable,column_default
        FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name,ordinal_position""").fetchall()
    for table in sorted(tables):
        lines.extend([f'## {table}：{tables[table]}','','| 字段 | 类型 | 可空 | 默认值 | 含义 |','|---|---|---|---|---|'])
        for t,col,typ,nullable,default in columns:
            if t!=table: continue
            desc=meaning.get(col)
            if table=='gene_set_history' and col=='set_id': desc='集合内部 ID；不设外键以保留删除后的历史'
            if table=='gene_set_history' and col=='created_at': desc='操作发生时间，带时区'
            if not desc: raise ValueError(f'Missing description: {table}.{col}')
            default=str(default or '-').replace('|','\\|')
            lines.append(f'| {col} | {typ} | {"是" if nullable=="YES" else "否"} | {default} | {desc} |')
        lines.append('')
    lines.extend(['## 数据库约束','', '以下是数据库实际约束定义；外键删除策略见定义中的 ON DELETE。',''])
    constraints=conn.execute("""SELECT c.relname,con.conname,pg_get_constraintdef(con.oid)
      FROM pg_constraint con JOIN pg_class c ON c.oid=con.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
      WHERE n.nspname='public' ORDER BY c.relname,con.conname""").fetchall()
    for table,name,definition in constraints: lines.append(f'- `{table}.{name}`: `{definition}`')
    lines.extend(['','## 索引',''])
    for table,name,definition in conn.execute("SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY tablename,indexname"):
        lines.append(f'- `{table}.{name}`: `{definition}`')
(root/'docs/数据字典与约束索引.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('Exported data dictionary:',len(columns),'columns and',len(constraints),'constraints.',flush=True)
