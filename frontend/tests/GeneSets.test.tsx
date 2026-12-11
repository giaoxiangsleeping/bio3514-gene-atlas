import React from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { GeneSets } from '../src/GeneSets'

const user={username:'fixture',role:'maintainer',csrf_token:'fixture-token'}
let model:{id:number;name:string;version:number;members:{id:number;symbol:string;external_id:string;namespace:string}[]}|null
let mutations:{method:string;body:unknown;csrf:string|null}[]

beforeEach(()=>{
 model={id:10,name:'候选A',version:1,members:[{id:2,symbol:'NUDT4B',external_id:'440672',namespace:'NCBI Gene'}]}
 mutations=[]
 vi.stubGlobal('fetch',vi.fn(async (input:RequestInfo|URL,options?:RequestInit)=>{
  const url=String(input);const method=options?.method||'GET'
  const reply=(data:unknown,status=200)=>({ok:status>=200&&status<300,status,json:async()=>structuredClone(data)})
  if(url==='/api/v1/gene-sets'&&method==='GET')return reply({items:model?[{id:model.id,name:model.name,version:model.version,member_count:model.members.length}]:[]})
  if(url==='/api/v1/gene-sets/history'&&method==='GET')return reply({items:[{id:1,set_id:10,action:'create',version:1,created_at:'Sat, 05 Dec 2026 08:00:00 GMT',details:{name:'候选A'}}],limit:200})
  if(url==='/api/v1/gene-sets/10'&&method==='GET')return model?reply(model):reply({error:'missing'},404)
  if(url==='/api/v1/gene-sets/10'&&(method==='PATCH'||method==='DELETE')){
   const body=JSON.parse(String(options?.body));const headers=new Headers(options?.headers)
   mutations.push({method,body,csrf:headers.get('X-CSRF-Token')})
   if(!model)return reply({error:'missing'},404)
   if(body.version!==model.version)return reply({error:'Set changed; refresh and retry'},409)
   if(method==='PATCH'){model={...model,name:body.name,version:model.version+1};return reply({id:model.id,name:model.name,version:model.version})}
   model=null;return reply({deleted:10})
  }
  return reply({error:'unexpected URL'},500)
 }))
})
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals()})

describe('collection management',()=>{
 it('loads collection history on request',async()=>{
  const person=userEvent.setup()
  render(<GeneSets user={user} authStatus="ready" goTo={()=>{}} snapshot=""/>)
  await person.click(screen.getByRole('button',{name:'查看记录'}))
  expect(await screen.findByText('创建集合 · 集合 #10')).toBeTruthy()
 })
 it('renames a collection and refreshes its displayed version',async()=>{
  const person=userEvent.setup()
  render(<GeneSets user={user} authStatus="ready" goTo={()=>{}} snapshot=""/>)
  await screen.findByRole('heading',{name:'候选A'})
  await person.click(screen.getByRole('button',{name:'重命名'}))
  const field=screen.getByLabelText('新的集合名称')
  await person.clear(field);await person.type(field,'新名称');await person.click(screen.getByRole('button',{name:'保存'}))
  await screen.findByRole('heading',{name:'新名称'})
  expect(screen.getByText('集合名称已更新。')).toBeTruthy()
  expect(mutations).toEqual([{method:'PATCH',body:{version:1,name:'新名称'},csrf:'fixture-token'}])
  expect(screen.getByText(/版本 2/)).toBeTruthy()
 })
 it('does not delete on cancel and removes only after confirmation',async()=>{
  const person=userEvent.setup();const confirm=vi.spyOn(window,'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
  render(<GeneSets user={user} authStatus="ready" goTo={()=>{}} snapshot=""/>)
  await screen.findByRole('heading',{name:'候选A'})
  await person.click(screen.getByRole('button',{name:'删除集合'}))
  expect(confirm).toHaveBeenCalledOnce();expect(mutations).toEqual([])
  expect(screen.getByRole('heading',{name:'候选A'})).toBeTruthy()
  await person.click(screen.getByRole('button',{name:'删除集合'}))
  await screen.findByText('集合已删除。')
  expect(mutations).toEqual([{method:'DELETE',body:{version:1},csrf:'fixture-token'}])
  expect(screen.queryByRole('heading',{name:'候选A'})).toBeNull()
 })
})
