const test=require('node:test');const assert=require('node:assert/strict');
let M;try{M=require('../ui/graph_math.js');}catch{}
test('spatial renderer math is present',()=>assert.ok(M,'The spatial graph implementation is missing'));
test('actual XYZ depth rotates into screen position, 2D ignores z',()=>{if(!M)return;const p={x:100,y:30,z:180};const c={yaw:0,pitch:0,mode:'3d',zoom:1,panX:0,panY:0};assert.notEqual(M.project(p,c).x,M.project(p,{...c,yaw:1}).x);assert.equal(M.project(p,{...c,mode:'2d'}).x,100);assert.ok(M.project({...p,z:1e6},c).scale>0);});
test('large graphs are bounded and search can find a hidden low-degree node',()=>{if(!M)return;const nodes=Array.from({length:1000},(_,i)=>({id:'n'+i,label:i===999?'Hidden target':'Node '+i,kind:'concept'}));const edges=nodes.slice(1).map(n=>({source:'n0',target:n.id,relation:'supports'}));let v=M.visible({nodes,edges},{limit:60});assert.equal(v.nodes.length,60);assert.ok(v.edges.length<=M.MAX_EDGES);v=M.visible({nodes,edges},{limit:60,search:'Hidden target'});assert.ok(v.nodes.some(n=>n.id==='n999'));});
test('focus includes exact neighborhood and matching relation filters',()=>{if(!M)return;const g={nodes:['a','b','c','d'].map(id=>({id,label:id})),edges:[{id:'1',source:'a',target:'b',relation:'supports'},{id:'2',source:'b',target:'c',relation:'contradicts'}]};assert.deepEqual(M.visible(g,{focus:'a',hops:1}).nodes.map(n=>n.id).sort(),['a','b']);assert.equal(M.visible(g,{relation:'contradiction'}).edges.length,1);assert.equal(M.relation('is adjacent to'),'association');assert.equal(M.relation('does not support'),'association');});
test('a map scope restricts the canvas while preserving full graph counts and degree',()=>{
 const g={nodes:['a','b','c','d'].map(id=>({id,label:id})),edges:[{id:'ab',source:'a',target:'b',relation:'supports'},{id:'ac',source:'a',target:'c',relation:'supports'},{id:'ad',source:'a',target:'d',relation:'contradicts'}]};
 const original=JSON.stringify(g),scope=['a','b'],view=M.visible(g,{scopeIds:scope,selected:'a',hubs:['a','c','d']});
 assert.deepEqual(view.nodes.map(n=>n.id).sort(),scope);assert.deepEqual(view.edges.map(e=>e.id),['ab']);
 assert.equal(view.total,4);assert.equal(view.matching,2);assert.equal(view.degree.get('a'),3);
 assert.equal(view.selection.totalNeighbors,3);assert.equal(view.selection.visibleNeighbors,1);assert.equal(view.selection.totalEdges,3);assert.equal(view.selection.visibleEdges,1);
 assert.equal(JSON.stringify(g),original);assert.deepEqual(scope,['a','b']);
});
test('an empty map scope stays empty and scope respects search, kind and relation filters',()=>{
 const g={nodes:[{id:'a',label:'Shared idea',kind:'concept'},{id:'b',label:'Evidence',kind:'evidence'},{id:'c',label:'Shared outside',kind:'concept'}],edges:[{id:'ab',source:'a',target:'b',relation:'supports'},{id:'ac',source:'a',target:'c',relation:'contradicts'}]};
 const empty=M.visible(g,{scopeIds:[],selected:'a',hubs:['a']});assert.equal(empty.nodes.length,0);assert.equal(empty.edges.length,0);assert.equal(empty.total,3);
 assert.deepEqual(M.visible(g,{scopeIds:['a','b'],search:'shared'}).nodes.map(n=>n.id),['a']);
 assert.deepEqual(M.visible(g,{scopeIds:['a','b'],kind:'evidence'}).nodes.map(n=>n.id),['b']);
 assert.equal(M.visible(g,{scopeIds:['a','b'],relation:'contradiction'}).edges.length,0);
 assert.equal(M.visible(g,{scopeIds:null}).nodes.length,3);
});
test('layout is deterministic, finite and does not modify source graph',()=>{if(!M)return;const nodes=Array.from({length:60},(_,i)=>({id:'n'+i,label:'Node '+i,kind:'concept',community:i%4}));const edges=nodes.slice(1).map((n,i)=>({source:n.id,target:'n'+i}));const copy=JSON.stringify({nodes,edges});const a=M.layout(nodes,edges);assert.deepEqual(a,M.layout(nodes,edges));assert.equal(copy,JSON.stringify({nodes,edges}));assert.ok(Object.values(a).every(p=>['x','y','z'].every(k=>Number.isFinite(p[k]))));assert.ok(Object.values(a).some(p=>p.z!==0));});
const graphNodes=(count,groups=1)=>Array.from({length:count},(_,i)=>({id:'n'+i,label:'Idea '+i,kind:'concept',community:i%groups}));
const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
function volume(points){
 const mean=key=>points.reduce((sum,p)=>sum+p[key],0)/points.length;
 const center={x:mean('x'),y:mean('y'),z:mean('z')};
 const cov=(a,b)=>points.reduce((sum,p)=>sum+(p[a]-center[a])*(p[b]-center[b]),0)/points.length;
 const xx=cov('x','x'),yy=cov('y','y'),zz=cov('z','z'),xy=cov('x','y'),xz=cov('x','z'),yz=cov('y','z');
 return (xx*yy*zz+2*xy*xz*yz-xx*yz*yz-yy*xz*xz-zz*xy*xy)/(xx+yy+zz)**3;
}
test('3D layout fills a volume instead of a thin or tilted plane',()=>{
 for(const groups of [1,4,60]){
  const nodes=graphNodes(60,groups),edges=nodes.slice(1).map((n,i)=>({source:n.id,target:'n'+i}));
  const points=Object.values(M.layout(nodes,edges,{mode:'3d'}));
  const spans=['x','y','z'].map(k=>Math.max(...points.map(p=>p[k]))-Math.min(...points.map(p=>p[k])));
  assert.ok(Math.min(...spans)>Math.max(...spans)*.45,'All three axes need meaningful extent');
  assert.ok(volume(points)>.009,'Covariance must retain volume even after rotating the cloud');
  assert.ok(points.every(p=>Math.hypot(p.x,p.y,p.z)<1200),'A bounded overview must not expand with each community');
 }
});
test('2D layout stays flat and finite independently of the volumetric layout',()=>{
 const nodes=graphNodes(60,4),points=Object.values(M.layout(nodes,[],{mode:'2d'}));
 assert.ok(points.every(p=>p.z===0&&Number.isFinite(p.x)&&Number.isFinite(p.y)));
 assert.ok(Math.max(...points.map(p=>p.x))-Math.min(...points.map(p=>p.x))>200);
});
test('real connections bring pairs together without collapsing them',()=>{
 const nodes=graphNodes(24),edges=Array.from({length:12},(_,i)=>({source:'n'+i,target:'n'+(23-i)}));
 const linked=M.layout(nodes,edges),unlinked=M.layout(nodes,[]);
 const average=positions=>edges.reduce((sum,e)=>sum+distance(positions[e.source],positions[e.target]),0)/edges.length;
 assert.ok(average(linked)<average(unlinked)*.75,'Edges must influence all-axis placement');
 assert.ok(edges.every(e=>distance(linked[e.source],linked[e.target])>40),'Connected nodes remain independently selectable');
});
test('community neighborhoods remain more compact than their separation',()=>{
 const nodes=graphNodes(24,2),edges=nodes.map((n,i)=>({source:n.id,target:'n'+((i+2)%24)}));
 const positions=M.layout(nodes,edges);let within=0,between=0,wn=0,bn=0;
 for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){
  const d=distance(positions[nodes[i].id],positions[nodes[j].id]);
  if(nodes[i].community===nodes[j].community){within+=d;wn++;}else{between+=d;bn++;}
 }
 assert.ok(within/wn<between/bn,'Structure must remain legible within the volume');
});
test('3D placement is deterministic under input permutations',()=>{
 const nodes=graphNodes(36,4),edges=nodes.slice(1).map((n,i)=>({source:n.id,target:'n'+i}));
 assert.deepEqual(M.layout(nodes,edges),M.layout([...nodes].reverse(),[...edges].reverse()));
});
test('dragging preserves camera depth and follows the exact screen delta',()=>{
 const p={x:140,y:-75,z:220};
 for(const camera of [{},{mode:'3d',yaw:1.1,pitch:-.7,zoom:1.8,panX:60,panY:-20},
  {mode:'3d',yaw:-.5,pitch:.4,zoom:.001},{mode:'3d',yaw:.9,pitch:.2,zoom:10},{mode:'2d',zoom:2}]){
  const before=M.project(p,camera),after=M.project(M.move(p,37,-19,camera),camera);
  assert.ok(Math.abs(after.x-before.x-37)<1e-8,'Horizontal drag must match cursor movement');
  assert.ok(Math.abs(after.y-before.y+19)<1e-8,'Vertical drag must match cursor movement');
  assert.ok(Math.abs(after.z-before.z)<1e-8,'Dragging must not jump toward the camera');
 }
});
test('hub-centered fitting contains every visible neighbor in a lopsided layout',()=>{
 const points=[{x:-1000,y:0,z:0},{x:900,y:140,z:0},{x:700,y:-180,z:0}],view={mode:'3d',yaw:0,pitch:0};
 const fitted=M.fit(points,view,1000,650,{center:points[0]});
 const hub=M.project(points[0],{...view,...fitted});
 assert.ok(Math.abs(hub.x)<1e-8&&Math.abs(hub.y)<1e-8);
 for(const p of points){const q=M.project(p,{...view,...fitted});assert.ok(Math.abs(q.x)<=410+1e-8&&Math.abs(q.y)<=240+1e-8);}
});
test('fitting a rotated volume remains finite and contains projected points',()=>{
 const points=Object.values(M.layout(graphNodes(180,12),[])).map(p=>({x:p.x*3,y:p.y*3,z:p.z*3}));
 const view={mode:'3d',yaw:1.2,pitch:-.8,zoom:4,panX:400,panY:-80};
 const fitted=M.fit(points,view,900,650,{center:points[0]});
 assert.ok(Object.values(fitted).every(Number.isFinite));
 for(const p of points){const q=M.project(p,{...view,...fitted});assert.ok(Math.abs(q.x)<=360+1e-8&&Math.abs(q.y)<=240+1e-8);}
 assert.deepEqual(M.fit([],view,900,650),{zoom:1,panX:0,panY:0});
});
test('maximum visible graph layout is bounded enough for interactive use',()=>{
 const nodes=graphNodes(180,12),edges=Array.from({length:360},(_,i)=>({source:'n'+i%180,target:'n'+((i*17+1)%180)}));
 const start=performance.now(),positions=M.layout(nodes,edges),elapsed=performance.now()-start;
 assert.equal(Object.keys(positions).length,180);
 assert.ok(elapsed<2000,`180-node layout took ${elapsed.toFixed(0)}ms`);
});
require('./graph_visibility.test.cjs');
