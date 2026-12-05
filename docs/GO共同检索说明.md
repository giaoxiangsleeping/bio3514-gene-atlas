# GO 术语共同检索

`GET /api/v1/proteins?go_all=GO:0005515,GO:0005634&species=9606&page=1&page_size=10` 按蛋白质返回同时匹配两个指定 GO ID 的结果。必须提供两个格式正确且不同的 GO ID；页码从 1 开始，页大小上限为 100。可选 `snapshot` 为 QuickGO 批次 ID；省略时选择最新完整配对。

在同一个可重复读事务中，查询先确定 UniProt 与 QuickGO 配对批次，再限定物种、UniProt 映射及 QuickGO 直接注释。排除 NOT，不传播祖先术语；对 GO ID 去重，两个术语都匹配才返回该蛋白质。结果按 accession 排序并分页，关联基因按所选 UniProt 批次返回。若术语含 ND 等证据，不能直接将其解释为具体功能已获证实。

独立测试 `tests/test_go_intersection.py` 使用多证据、NOT、旧新快照和多基因映射夹具，覆盖去重、批次隔离、分页和非法输入。真实快照中，GO:0005515 与 GO:0005634 的交集包含 A0A024RBG1（NUDT4B），实际前端查询、详情跳转和返回已检查。当前 GO 共同检索不包含 CSV 导出或层级传播。
