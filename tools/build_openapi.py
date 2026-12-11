"""Generate the OpenAPI description of the current Flask routes."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
S = {'type': 'string'}
I = {'type': 'integer'}
B = {'type': 'boolean'}
def obj(**properties): return {'type': 'object', 'properties': properties}
def arr(item): return {'type': 'array', 'items': item}
def ref(name): return {'$ref': '#/components/schemas/' + name}
def nullable(schema): return {**schema, 'nullable': True}
def paged(item, **extra): return obj(items=arr(item), page=I, page_size=I, total=I, **extra)
gene = obj(id=I, namespace=S, external_id=S, symbol=nullable(S))
protein = obj(accession=S, name=nullable(S), species_id=I)
snapshot = obj(quickgo_id=I, uniprot_id=I, retrieved_at=S, sha256=S, uniprot_release=nullable(S))
setbase = obj(id=I, name=S, version=I)
counts = obj(proteins=I, annotations=I)
batch = obj(id=I, retrieved_at=S, release=nullable(S), sha256=S, status=S, input_count=I,
            inserted_count=I, duplicate_count=I, rejected_count=I, updated_count=I,
            source_name=S, source_url=S, mapping_audit_status=S, candidates_returned=nullable(I),
            candidates_examined=nullable(I), candidates_unexamined=nullable(I), mapping_query=nullable(S))
annotation = obj(external_id=S, go_id=S, go_name=S, aspect=S, qualifier=S, is_not=B,
                 evidence_code=S, reference=S, assigned_by=S, annotation_date=nullable(S), ontology_version=S)
schemas = {
    'Error': obj(error=S, version=I, missing=arr(I)), 'Gene': gene,
    'Snapshot': snapshot, 'Protein': protein, 'Annotation': annotation, 'ImportBatch': batch,
    'Session': obj(username=S, role=S, csrf_token=S),
    'Set': obj(id=I, name=S, version=I, created_at=S, member_count=I, members=arr(gene)),
    'SetVersion': setbase,
}
paths = {}
def param(name, where='query', required=False, schema=None, description=''):
    return {'name': name, 'in': where, 'required': required, 'schema': schema or S, 'description': description or name}
page = [param('page', schema={'type':'integer','minimum':1,'maximum':10000,'default':1}),
        param('page_size', schema={'type':'integer','minimum':1,'maximum':100,'default':20})]
snap = param('snapshot', schema={'type':'integer','minimum':1}, description='已配对的 QuickGO 导入批次 ID；省略时选择最新快照。')
species = param('species', description='NCBI 分类 ID；统计和双 GO 查询默认 9606。')
csrf = param('X-CSRF-Token','header',True,description='登录或 session 接口返回的 CSRF 令牌。')
def body(schema, example):
    return {'required':True,'content':{'application/json':{'schema':{**schema,'required':list(example)},'example':example}}}
def example_for(schema, name=''):
    if '$ref' in schema: return example_for(schemas[schema['$ref'].rsplit('/',1)[1]], name)
    if schema.get('nullable'): return None
    kind=schema.get('type')
    if kind=='object': return {k:example_for(v,k) for k,v in schema.get('properties',{}).items()}
    if kind=='array': return [example_for(schema['items'],name)]
    if kind=='integer': return {'species_id':9606,'species':9606,'page_size':20,'limit':100}.get(name,1)
    if kind=='boolean': return False
    return {'namespace':'NCBI Gene','external_id':'440672','symbol':'NUDT4B',
            'accession':'A0A024RBG1','go_id':'GO:0005515','error':'示例错误说明',
            'username':'maintainer','role':'maintainer','csrf_token':'示例令牌',
            'sha256':'0'*64,'retrieved_at':'Sat, 05 Dec 2026 08:54:49 GMT'}.get(name,'示例')
def response(schema, description='成功', media='application/json'):
    payload={'schema':schema}
    payload['example']=example_for(schema) if media=='application/json' else 'gene_id,namespace,external_id,symbol\n1,NCBI Gene,440672,NUDT4B\n'
    return {'description':description,'content':{media:payload}}
def add(path,method,summary,success,params=(),request=None,protected=False,write=False,created=False,extra=()):
    allparams=list(params)
    for name in ('set_id','gene_id','batch_id','accession'):
        if '{'+name+'}' in path: allparams.insert(0,param(name,'path',True,S if name=='accession' else I))
    if write: allparams.append(csrf)
    op={'summary':summary,'operationId':method+'_'+path.replace('/','_').replace('{','').replace('}','').strip('_'),
        'parameters':allparams,'responses':{str(201 if created else 200):response(success),
        '400':response(ref('Error'),'请求参数或 JSON 无效'), '503':response(ref('Error'),'数据库或认证配置不可用')}}
    if protected: op['security']=[{'sessionCookie':[]}];op['responses']['401']=response(ref('Error'),'未登录')
    if protected or write: op['responses']['403']=response(ref('Error'),'权限或 CSRF 校验失败')
    for status,desc in extra: op['responses'][str(status)]=response(ref('Error'),desc)
    if request: op['requestBody']=request
    paths.setdefault('/api/v1'+path,{})[method]=op

add('/health','get','数据库健康检查',obj(status=S))
add('/snapshots','get','可用的配对快照',obj(items=arr(snapshot),limit=I))
add('/genes','get','按名称、ID、物种或 GO 筛选基因',paged({**gene,'properties':{**gene['properties'],'species_id':I}},snapshot=nullable(snapshot)),[*page,snap,species,param('q',schema={'type':'string','maxLength':100}),param('go',description='GO: 后跟 7 位数字')],extra=[(404,'指定快照不存在')])
add('/genes/{gene_id}','get','查看基因、别名和蛋白',obj(**gene['properties'],species_id=I,aliases=arr(S),proteins=arr(obj(accession=S,name=nullable(S))),snapshot=snapshot),[snap],extra=[(404,'基因或快照不存在')])
add('/proteins','get','两个不同 GO 直接注释的交集',paged(obj(**protein['properties'],genes=arr(gene)),snapshot=nullable(snapshot),go_all=arr(S)),[*page,snap,species,param('go_all',required=True,description='两个不同的 GO ID，逗号分隔。')],extra=[(404,'指定快照不存在')])
add('/proteins/{accession}/annotations','get','蛋白注释及证据（包括 NOT）',paged(annotation,protein=protein,snapshot=snapshot),[*page,snap],extra=[(404,'蛋白或快照不存在')])
add('/statistics/annotations','get','按 GO 类别与证据统计',obj(species=I,batch=nullable(obj(id=I,retrieved_at=S,sha256=S)),totals=counts,aspects=arr(obj(category=S,**counts['properties'])),evidence=arr(obj(category=S,**counts['properties']))),[species,snap],extra=[(404,'指定快照不存在')])
add('/import-batches','get','列出导入批次',paged(batch),page)
add('/import-batches/{batch_id}','get','批次与未映射记录',obj(batch=batch,rejections=paged(obj(id=I,source_identifier=nullable(S),reason=S)),unmapped=obj(status=S,items=arr(obj(id=I,accession=S,reason=S,details=obj())),page=I,page_size=I,total=nullable(I))),[*page,param('unmapped_page',schema={'type':'integer','minimum':1,'maximum':10000,'default':1})],extra=[(404,'批次不存在')])
add('/import-failures','get','维护者查看失败导入原因',paged(obj(id=I,snapshot_name=S,sha256=nullable(S),error_type=S,reason=S,occurred_at=S)),page,protected=True)
add('/auth/login','post','维护者登录并获取 Cookie 和 CSRF',ref('Session'),request=body(obj(username=S,password=S),{'username':'maintainer','password':'示例密码'}),extra=[(401,'凭据错误')])
paths['/api/v1/auth/login']['post']['responses']['200']['headers']={'Set-Cookie':{'description':'HttpOnly、SameSite=Strict 的本机会话 Cookie','schema':{'type':'string'}}}
add('/auth/session','get','当前会话',ref('Session'),protected=True)
add('/auth/logout','post','退出当前会话',obj(message=S),protected=True,write=True)
add('/gene-sets','get','当前维护者的集合',obj(items=arr(ref('Set')),limit=I),protected=True)
add('/gene-sets/history','get','当前维护者的最近 200 条集合操作历史',obj(items=arr(obj(id=I,set_id=I,action=S,version=I,details=obj(),created_at=S)),limit=I),protected=True)
add('/gene-sets','post','创建集合',ref('Set'),request=body(obj(name=S),{'name':'候选集合'}),protected=True,write=True,created=True,extra=[(409,'集合名冲突')])
add('/gene-sets/{set_id}','get','查看集合及成员',ref('Set'),protected=True,extra=[(404,'集合不存在或无权访问')])
add('/gene-sets/{set_id}','patch','重命名集合',ref('SetVersion'),request=body(obj(name=S,version=I),{'name':'新名称','version':1}),protected=True,write=True,extra=[(404,'集合不存在或无权访问'),(409,'名称或版本冲突')])
add('/gene-sets/{set_id}','delete','删除集合',obj(deleted=I),request=body(obj(version=I),{'version':1}),protected=True,write=True,extra=[(404,'集合不存在或无权访问'),(409,'版本冲突')])
add('/gene-sets/{set_id}/members','post','批量加入基因',obj(added=I,already_present=I,version=I),request=body(obj(version=I,gene_ids=arr(I)),{'version':1,'gene_ids':[1,2]}),protected=True,write=True,extra=[(404,'集合不存在或无权访问'),(409,'版本冲突')])
add('/gene-sets/{set_id}/members/{gene_id}','delete','移除基因',obj(removed=I,version=I),request=body(obj(version=I),{'version':1}),protected=True,write=True,extra=[(404,'集合或成员不存在'),(409,'版本冲突')])
add('/gene-sets/{set_id}/comparison','get','集合交集、并集和差集',obj(left=setbase,right=setbase,intersection=arr(gene),union=arr(gene),left_only=arr(gene),right_only=arr(gene)),[param('other',required=True,schema={'type':'integer','minimum':1})],protected=True,extra=[(404,'集合不存在或无权访问')])
add('/gene-sets/{set_id}/export','get','导出 UTF-8 BOM CSV',S,protected=True,extra=[(404,'集合不存在或无权访问'),(409,'超过导出上限')])
paths['/api/v1/gene-sets/{set_id}/export']['get']['responses']['200']=response(S,'CSV 附件，列 gene_id,namespace,external_id,symbol','text/csv')
spec={'openapi':'3.0.3','info':{'title':'BIO3514 Gene Atlas API','version':'1.0.0',
      'description':'本机课程项目。请求和响应示例仅展示字段形状，具体 ID 和数值以实际数据为准。日期为 Flask HTTP 日期字符串；筛选排除 NOT 且不传播祖先。集合写入需要会话和 CSRF，版本冲突返回 409。'},
      'servers':[{'url':'http://127.0.0.1:5000','description':'本机 Flask'}, {'url':'http://127.0.0.1:8080','description':'Nginx 部署'}],
      'paths':paths,'components':{'securitySchemes':{'sessionCookie':{'type':'apiKey','in':'cookie','name':'session'}},'schemas':schemas}}
output=root/'docs'/'openapi.json'
output.write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Wrote',len(paths),'paths and',sum(len(v) for v in paths.values()),'operations')
