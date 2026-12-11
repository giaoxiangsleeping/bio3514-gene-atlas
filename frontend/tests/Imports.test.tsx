import React from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ImportsPage } from '../src/Imports'

afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals()})

describe('failed import records',()=>{
 it('lets a maintainer load failure reasons',async()=>{
  vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
   const url=String(input)
   if(url.startsWith('/api/v1/import-batches'))return {ok:true,json:async()=>({items:[],page:1,page_size:8,total:0})}
   if(url.startsWith('/api/v1/import-failures'))return {ok:true,json:async()=>({items:[{id:1,snapshot_name:'fixture.gz',error_type:'ValueError',reason:'fixture error',occurred_at:'Sat, 05 Dec 2026 08:00:00 GMT'}]})}
   return {ok:false,status:404}
  }))
  const person=userEvent.setup()
  render(<ImportsPage isMaintainer/>)
  await person.click(screen.getByRole('button',{name:'查看记录'}))
  expect(await screen.findByText('fixture.gz')).toBeTruthy()
  expect(screen.getByText(/fixture error/)).toBeTruthy()
 })
 it('does not display failure details to visitors',()=>{
  vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({items:[],page:1,page_size:8,total:0})})))
  render(<ImportsPage/>)
  expect(screen.queryByText('导入失败记录')).toBeNull()
 })
})
