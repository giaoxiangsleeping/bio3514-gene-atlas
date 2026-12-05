# 数据与数据库重建材料

项目使用 UniProtKB 人类已审核蛋白条目及经 QuickGO 获取的 GO 注释和术语，保存为两个 gzip 压缩 JSON 快照。数据是为课程项目筛选的子集，不代表完整的人类基因或蛋白质数据库。

| 文件 | 获取时间（UTC） | UniProt 版本 | 内容 |
|---|---|---|---|
| `snapshot.json.gz` | 2026-12-05 05:41:06 | 2026_04 | 200 条蛋白条目、768 条注释、229 个 GO 术语；未保存筛选排除清单 |
| `snapshot_audited.json.gz` | 2026-12-05 08:54:49 | 2026_04 | 同样的条目、注释和术语，另保存本次采集的筛选审计 |

这两个文件的 `entries`、`annotations`、`terms` 内容相同，获取时间和审计元数据不同，因此文件校验和不同。每份快照都包含 4 条 `NOT` 注释；系统的正向检索和统计排除这些记录，蛋白注释详情保留它们。快照记录获取时间、UniProt 版本和查询信息；QuickGO 的官方数据版本未记录，不应将快照获取时间当作官方版本号。

新快照的筛选是在 UniProt 返回的前 500 条候选中，按照 accession 顺序检查，选到 200 条即停止；已检查 201 条，其中 1 条不满足简化映射规则，299 条未检查。详见 `../docs/映射筛选记录_新快照.md`。旧快照的筛选排除情况未被记录，不能用新快照推断旧快照的历史。

## 完整性与重建

`SHA256SUMS` 保存两个压缩文件的 SHA-256。项目根目录可执行：

```powershell
.\.venv\Scripts\python.exe data\verify_snapshots.py
```

脚本校验文件摘要、压缩 JSON 可读性和预期记录数。该校验能发现文件变化，不证明来源数据本身的生物学正确性。完整的数据库初始化、导入顺序和验证步骤见 `../docs/部署与数据库重建说明.md`；建表和迁移文件位于 `../database/`，导入程序为 `../backend/import_snapshot.py`。

`fetch_snapshot.py` 是再次访问外部服务获取新数据的程序，依赖 `data/requirements.txt`；数据源可能变化，新获取的文件不保证与既有快照相同，也不保证能复现旧筛选过程。重建现有项目时应使用随附快照，无须重新下载。程序默认拒绝覆盖已有输出。

这些材料重建公共参考数据、表结构及新创建的维护者账户；它们**不是现有数据库的完整备份**，不包含当前维护者密码、用户创建的候选集合及其成员。

## 来源与归属

- 蛋白条目：UniProt Consortium，UniProtKB，查询条件 `(organism_id:9606) AND (reviewed:true) AND (database:GeneID)`，按 accession 排序；查询 URL 和 UniProt 版本保存在各快照中。数据来源见 [UniProt](https://www.uniprot.org/)；UniProt 的数据集描述声明 CC BY 4.0，见 [UniProt 数据集许可信息](https://sparql.uniprot.org/.well-known/void)。具体发布快照前仍应核对 UniProt 对所用 REST 数据及第三方嵌入内容的适用条款。
- GO 术语和注释：通过 [EMBL-EBI QuickGO](https://www.ebi.ac.uk/QuickGO/) 接口获取；QuickGO 提供 Gene Ontology 术语和注释数据。Gene Ontology Consortium 数据及产品按 [GO 使用与许可说明](https://geneontology.org/docs/use-and-license/) 采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，包含署名及免责声明要求；本项目对数据进行了子集筛选、格式打包和数据库字段转换。数据按原样提供，无保证；权利及免责声明以原许可为准。
- QuickGO 注释中的 `assignedBy`、`reference` 和其他来源字段保留在快照中；数据库详情保留对应的来源和参考信息。有关 GOA/QuickGO 数据引用，请参阅 [EMBL-EBI GOA 常见问题](https://www.ebi.ac.uk/GOA/faq)。第三方来源字段可能有各自要求，不能仅凭 GO 的许可页面断言所有嵌入内容使用条款完全相同。

以上数据许可与项目源代码及前端模板的许可是不同事项；前端模板归属见 `../frontend/TEMPLATE.md`。本文件不为尚未选定的项目自有代码许可证作声明。
