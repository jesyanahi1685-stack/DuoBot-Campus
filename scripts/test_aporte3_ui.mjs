import assert from 'node:assert/strict';
import test from 'node:test';
import { readFile } from 'node:fs/promises';
const fixture = JSON.parse(await readFile(new URL('./fixtures/chart-specs.json',import.meta.url),'utf8'));
for (const app of ['admin','estudiantes']) {
 const { parseHistory, parseConversation, quotaFromError, requiresPremium, getHistory } = await import(`../apps/${app}/lib/history.ts`);
 const { parseCharts } = await import(`../apps/${app}/lib/chart-spec.ts`);
 const item = {id:'id-1', title:'Consulta de prueba',updated_at:'2026-12-05T12:00:00Z'};
 test(`${app}: validates private history list`,()=>{
   assert.deepEqual(parseHistory([item,null,{...item,updated_at:'invalid'}]),[item]);
   assert.throws(()=>parseHistory({items:[]}));
 });
 test(`${app}: restores text and valid charts, rejects wrong ID and invalid messages`,()=>{
   const data={id:item.id,messages:[{role:'user',content:'Pregunta'},{role:'assistant',content:'',charts:[...fixture.valid,null]}]};
   assert.deepEqual(parseConversation(data,item.id,parseCharts)[1].charts,fixture.valid);
   assert.throws(()=>parseConversation(data,'other',parseCharts));
   assert.throws(()=>parseConversation({id:item.id,messages:[{role:'system',content:'bad'}]},item.id,parseCharts));
 });
 test(`${app}: only explicit premium code and quota values`,()=>{
   assert.equal(requiresPremium({reply:'premium_required'}),false);
   assert.equal(requiresPremium({premium_required:true}),true);
   assert.equal(requiresPremium({code:'permission_denied'}),false);
   assert.deepEqual(quotaFromError({code:'quota_exceeded',limit:10,remaining:0}),{limit:10,remaining:0});
   assert.equal(quotaFromError({code:'other',limit:10,remaining:0}),null);
   assert.equal(quotaFromError({code:'quota_exceeded',limit:'10',remaining:0}),null);
 });
 test(`${app}: history uses authenticated GET, cancellation and errors`,async t=>{
   const c=new AbortController();
   const mock=t.mock.method(globalThis,'fetch',async (url,options)=>{
     assert.equal(options.headers.Authorization,'Bearer sample');
     assert.equal(options.signal,c.signal);
     assert.equal(options.cache,'no-store');
     assert.equal(url,'https://example.test/conversations/id%2F1');
     return Response.json({id:'id/1',messages:[]});
   });
   assert.equal((await getHistory('https://example.test','sample',c.signal,'id/1')).unauthorized,false);
   mock.mock.mockImplementation(async()=>Response.json({}, {status:401}));
   assert.equal((await getHistory('https://example.test','sample',c.signal)).unauthorized,true);
   mock.mock.mockImplementation(async()=>Response.json({}, {status:404}));
   await assert.rejects(getHistory('https://example.test','sample',c.signal,'x'),/No se encontró/);
   mock.mock.mockImplementation(async()=>{c.abort();return Response.json([])});
   await assert.rejects(getHistory('https://example.test','sample',c.signal),{name:'AbortError'});
 });
}
test('history helpers and panel are identical in both applications',async()=>{
 for(const path of ['lib/history.ts','components/HistoryPanel.tsx']) {
   assert.deepEqual(await readFile(new URL(`../apps/admin/${path}`,import.meta.url)),await readFile(new URL(`../apps/estudiantes/${path}`,import.meta.url)));
 }
});
