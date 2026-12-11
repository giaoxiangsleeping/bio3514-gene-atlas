# BIO3514 基因功能注释数据库 API 文档

机器可读的 OpenAPI 3.0 规范见 `openapi.json`；它与 Flask 路由的覆盖关系由 `tests/test_openapi.py` 检查。

本文依据当前 Flask 实现编写，适用于本机开发环境。接口根地址为 `http://127.0.0.1:5000/api/v1`；前端开发服务器通过 `/api` 代理访问同一后端。除 CSV 外，响应为 JSON。路径中的 `gene_id`、`set_id` 和 `batch_id` 是本系统的数据库 ID，不等同于 NCBI Gene ID。

## 通用约定

- 公开查询无需登录；候选集合接口仅维护者可用，且只能操作本人集合。系统没有开放自助注册。
- 分页参数 `page` 默认为 1，范围 1–10000；`page_size` 默认为 20，范围 1–100。分页响应一般包含 `items`、`page`、`page_size` 和 `total`。
- 部分查询支持 `snapshot`：传入已完成配对的 **QuickGO 导入批次 ID**，省略时使用最新配对。指定不存在或未完成的快照返回 404；没有可用快照时，列表为空或详情返回 404。快照限定基因与蛋白质的关联及注释记录，基因名、蛋白名和别名是共享的当前值，并非历史版本。
- GO 编号示例 `GO:0005515`。GO 查询按直接注释匹配，不自动扩展上下位关系，且排除 `NOT` 注释。蛋白注释详情则展示全部记录，包括 `is_not` 为 `true` 的记录。
- 时间字段由 Flask 序列化为 HTTP 日期字符串，例如 `Sat, 01 Feb 2025 00:00:00 GMT`。实际值以数据库为准。
- 常见错误：400 参数或请求体不合法；401 未登录或用户名密码错误；403 权限或 CSRF 校验失败；404 资源不存在或不属于当前用户；409 名称、版本或导出数量冲突；503 数据库不可用或认证未配置。错误主体通常为 `{"error":"错误说明"}`，版本冲突可能额外返回当前 `version`，未知基因可能返回 `missing`。

## 接口目录

以下路径均相对于上述根地址。每行对应一个实际 HTTP 操作。

| 方法 | 路径 | 权限 | 用途 |
|---|---|---|---|
| GET | `/health` | 公开 | 数据库连接健康检查 |
| GET | `/snapshots` | 公开 | 列出可用快照 |
| GET | `/genes` | 公开 | 搜索基因 |
| GET | `/genes/{gene_id}` | 公开 | 查看基因详情 |
| GET | `/proteins` | 公开 | 查询同时匹配两个 GO 词的蛋白质 |
| GET | `/proteins/{accession}/annotations` | 公开 | 查看蛋白质 GO 注释 |
| GET | `/statistics/annotations` | 公开 | 查看注释统计 |
| GET | `/import-batches` | 公开 | 查看导入批次 |
| GET | `/import-batches/{batch_id}` | 公开 | 查看批次及筛选记录 |
| GET | `/import-failures` | 维护者 | 查看导入失败原因 |
| POST | `/auth/login` | 公开 | 维护者登录 |
| GET | `/auth/session` | 已登录 | 查看当前会话和 CSRF 令牌 |
| POST | `/auth/logout` | 已登录＋CSRF | 退出登录 |
| GET | `/gene-sets` | 维护者 | 列出本人集合 |
| GET | `/gene-sets/history` | 维护者 | 查看本人最近 200 条集合操作记录 |
| POST | `/gene-sets` | 维护者＋CSRF | 创建集合 |
| GET | `/gene-sets/{set_id}` | 维护者 | 查看集合和成员 |
| PATCH | `/gene-sets/{set_id}` | 维护者＋CSRF | 修改集合名称 |
| DELETE | `/gene-sets/{set_id}` | 维护者＋CSRF | 删除集合 |
| GET | `/gene-sets/{set_id}/export` | 维护者 | 导出集合 CSV |
| POST | `/gene-sets/{set_id}/members` | 维护者＋CSRF | 批量添加成员 |
| DELETE | `/gene-sets/{set_id}/members/{gene_id}` | 维护者＋CSRF | 移除一个成员 |
| GET | `/gene-sets/{set_id}/comparison` | 维护者 | 比较两个集合 |

## 公开查询

### GET /health

执行数据库连接检查，成功返回 `{"status":"ok"}`。数据库连接失败返回 503；它不是所有业务功能的完整测试。

### GET /snapshots

返回 `{items, limit}`，最多 100 项，按时间倒序。每项字段：`quickgo_id`、`uniprot_id`、`retrieved_at`、`sha256`、`uniprot_release`。查询其他接口时，把所需项的 `quickgo_id` 作为 `snapshot` 参数。

### GET /genes

参数：`q`（可选，最多 100 字符，匹配基因编号、名称、别名或蛋白 accession）、`species`（可选，最多 9 位数字的物种分类 ID，例如 9606）、`go`（可选，一个 GO 编号）、`snapshot`、`page`、`page_size`。响应包括分页字段和 `snapshot`；每条 `items` 包含 `id`、`namespace`、`external_id`、`symbol`、`species_id`。

例如：

```text
GET /api/v1/genes?q=NUDT4B&species=9606&page=1&page_size=20
```

### GET /genes/{gene_id}

可传 `snapshot`。成功时直接返回基因对象，除上述基因字段外包含字符串数组 `aliases`、蛋白数组 `proteins`（每项 `accession`、`name`）和 `snapshot`。

### GET /proteins

必填参数 `go_all` 必须是两个不同的 GO 编号，以逗号分隔；可选 `species` 默认为 `9606`，须为正的数字分类 ID；另支持 `snapshot`、`page`、`page_size`。结果包括分页字段、`snapshot`、`go_all`；每个蛋白包括 `accession`、`name`、`species_id`、`genes`。`genes` 每项含 `id`、`namespace`、`external_id`、`symbol`。

```text
GET /api/v1/proteins?go_all=GO:0005515,GO:0005634&species=9606
```

### GET /proteins/{accession}/annotations

`accession` 最长 32 字符；支持 `snapshot`、`page`、`page_size`。响应包括 `protein`（`accession`、`name`、`species_id`）、分页字段及 `snapshot`。`items` 包含 `external_id`、`go_id`、`go_name`、`aspect`、`qualifier`、`is_not`、`evidence_code`、`reference`、`assigned_by`、`annotation_date`、`ontology_version`；部分来源字段可能为空。

### GET /statistics/annotations

可选 `species`（默认 9606，正的数字分类 ID）和 `snapshot`。响应包含 `species`、`batch`（`id`、`retrieved_at`、`sha256`，无可用快照时为 null）、`totals`（`proteins`、`annotations`）、`aspects` 和 `evidence`。两个分组数组的每项均为 `category`、`proteins`、`annotations`。

统计排除 `NOT`，包含 `ND` 证据；`ND` 表示无可用生物学数据，不代表已证实功能。蛋白数在每个分组内去重，多个分组的蛋白数不可直接相加。

### GET /import-batches

支持 `page`、`page_size`。响应包括分页字段；批次字段为 `id`、`retrieved_at`、`release`、`sha256`、`status`、`input_count`、`inserted_count`、`duplicate_count`、`rejected_count`、`updated_count`、`source_name`、`source_url`。

### GET /import-batches/{batch_id}

支持 `page`、`page_size`、`unmapped_page`（默认 1，范围 1–10000）。`page` 控制 `rejections`，`unmapped_page` 控制 `unmapped`，二者共享 `page_size`。响应包括：

- `batch`：基本批次字段，另含 `mapping_audit_status`、`candidates_returned`、`candidates_examined`、`candidates_unexamined`、`mapping_query`。
- `rejections`：分页结果；项包含 `id`、`source_identifier`、`reason`。
- `unmapped`：包含 `status` 和分页字段；项包含 `id`、`accession`、`reason`、`details`。只有审计状态为 `complete` 时 `total` 才是已记录数量；未记录或不适用时为 null，不能解释为零。

导入失败会回滚，失败的批次不会保留。数据库可用时，失败原因单独保存在 `import_failure` 中；如果数据库不可用，无法保证保存该记录。

### GET /import-failures

需要维护者会话。支持 `page`、`page_size`，返回分页字段；每项包含 `id`、`snapshot_name`、`sha256`（文件不可读取时可能为空）、`error_type`、`reason` 和 `occurred_at`。记录只保存文件名，不保存本机路径；迁移前的失败记录无法补录。

## 认证与维护者接口

### POST /auth/login

请求 JSON：`{"username":"维护者用户名","password":"维护者密码"}`。成功返回 `username`、`role` 和 `csrf_token`，同时通过 `Set-Cookie` 建立会话；不要在文档或公开代码中填写实际密码。用户名长度 1–100，密码长度 1–256。

### GET /auth/session

已登录时返回 `username`、`role`、`csrf_token`。未登录返回 401。

### POST /auth/logout

需要会话 Cookie 和请求头 `X-CSRF-Token: <csrf_token>`。成功返回 `{"message":"Logged out"}`。令牌来自登录或 session 响应，不能使用示例字符串作为实际令牌。

### 集合的通用规则

集合 API 要求维护者会话；所有写操作还要求 `X-CSRF-Token` 请求头以及 JSON 请求体。除创建外，写入请求须携带当前整数 `version`。版本冲突返回 409，应重新获取集合再由用户决定是否重试。集合名去除首尾空格后长度为 1–100，且同一用户不能重名。每个集合最多 1000 个基因，每次添加 1–100 个基因 ID；添加时会去重。集合基因使用内部 `gene_id`。

### GET /gene-sets

返回 `items` 和 `limit`（500）。每项为 `id`、`name`、`version`、`created_at`、`member_count`；仅列出本人集合，最多 500 项。

### GET /gene-sets/history

返回本人最近 200 条集合操作记录及 `limit`。每项包括 `id`、`set_id`、`action`、`version`、`details` 和 `created_at`；包括创建、改名、成员变更和删除。迁移前发生的操作无法追溯；集合删除后历史仍保留。集合写入及其历史记录在同一事务中提交或回滚。

### POST /gene-sets

请求 `{"name":"候选集合"}`。成功返回 201，主体包含 `id`、`name`、`version`、`created_at`。

### GET /gene-sets/{set_id}

响应包含 `id`、`name`、`version`、`created_at` 和 `members`；成员项包含 `id`、`namespace`、`external_id`、`symbol`。

### PATCH /gene-sets/{set_id}

请求 `{"name":"新名称","version":1}`；成功返回 `id`、`name`、`version`。名称实际改变时版本递增；相同名称不递增。应使用读取时返回的实际版本。

### DELETE /gene-sets/{set_id}

请求 `{"version":1}`，成功返回 `{"deleted":集合ID}`。删除集合及成员关联，不删除公共基因数据。

### GET /gene-sets/{set_id}/export

返回 UTF-8 BOM 编码的 `text/csv` 附件，列为 `gene_id,namespace,external_id,symbol`，最多 1000 行成员。响应带 `Content-Disposition` 和 `Cache-Control: private, no-store`。为降低电子表格公式注入风险，危险开头的值会加英文单引号。

### POST /gene-sets/{set_id}/members

请求 `{"gene_ids":[2,3],"version":1}`，响应包含 `added`、`already_present`、`version`；只有实际添加成员才增加版本。ID 仅为格式示例，必须使用实际存在的内部基因 ID。未知 ID 返回 400 和 `missing`，不会部分添加。

### DELETE /gene-sets/{set_id}/members/{gene_id}

请求 `{"version":1}`，成功返回 `removed` 和更新后的 `version`。不存在的成员返回 404。

### GET /gene-sets/{set_id}/comparison

必填参数 `other` 为另一个本人集合的正整数 ID。响应含 `left`、`right`（各含 `id`、`name`、`version`）及 `intersection`、`union`、`left_only`、`right_only`，各数组中的基因字段与集合成员相同。

## 本机快速验证

在数据库和后端已启动时，可在浏览器访问 `http://127.0.0.1:5000/api/v1/health` 和 `http://127.0.0.1:5000/api/v1/genes?q=NUDT4B`。浏览器看到 JSON 文本是 API 的正常结果；可视化页面请访问前端地址。维护接口由前端管理会话与 CSRF，手动调用时需同时保存 Cookie 和令牌。

当前配置面向本机开发：会话 Cookie 为 HttpOnly、SameSite=Strict，但未启用 Secure；登录没有限流。公网部署前需要单独完成 HTTPS、安全配置和身份认证加固。
