const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../ui/graph_math.js');

function hubGraph(neighbors=34,others=565){
 const nodes=[{id:'hub',label:'Main hub'},...Array.from({length:neighbors},(_,i)=>({id:'leaf'+i,label:'Connected idea '+i})),...Array.from({length:others},(_,i)=>({id:'ring'+i,label:'Other idea '+i}))];
 const edges=[...Array.from({length:neighbors},(_,i)=>({id:'spoke'+i,source:'hub',target:'leaf'+i,relation:'supports'})),...Array.from({length:others},(_,i)=>({id:'ring-edge'+i,source:'ring'+i,target:'ring'+((i+1)%others),relation:'related_to'}))];
 return {nodes,edges};
}

test('selecting a 34-neighbor hub in a dense overview keeps all 34 actual connections',()=>{
 const graph=hubGraph();
 const view=M.visible(graph,{selected:'hub',limit:60});
 assert.equal(view.nodes.length,60);
 assert.equal(view.edges.filter(e=>e.source==='hub'||e.target==='hub').length,34);
 assert.equal(view.selection.totalNeighbors,34);
 assert.equal(view.selection.visibleNeighbors,34);
 assert.equal(view.selection.visibleEdges,34);
});

test('a bounded hub view reports displayed neighbors separately from full-graph degree',()=>{
 const graph=hubGraph(80,100);
 const view=M.visible(graph,{selected:'hub',focus:'hub',hops:1,limit:40});
 assert.equal(view.nodes.length,40);
 assert.equal(view.selection.totalNeighbors,80);
 assert.equal(view.selection.eligibleNeighbors,80);
 assert.equal(view.selection.visibleNeighbors,39);
 assert.equal(view.selection.visibleEdges,39);
});

test('parallel relationships cannot use the entire edge budget before other visible hub neighbors',()=>{
 const graph=hubGraph(34,0);
 graph.edges.unshift(...Array.from({length:500},(_,i)=>({id:'parallel'+i,source:'hub',target:'leaf0',relation:'related_to'})));
 const view=M.visible(graph,{selected:'hub',focus:'hub',hops:1,limit:60});
 assert.equal(view.edges.length,M.MAX_EDGES);
 assert.equal(new Set(view.edges.map(e=>e.target)).size,34);
 assert.equal(view.selection.totalEdges,534);
 assert.equal(view.selection.visibleNeighbors,34);
});

test('relationship filters prioritize matching hub neighbors without changing stored connections',()=>{
 const graph=hubGraph(40,100);
 for(let i=0;i<40;i++)for(let j=0;j<6;j++)graph.edges.push({id:`other-${i}-${j}`,source:'leaf'+i,target:'ring'+j,relation:'related_to'});
 graph.edges.push({id:'opposition',source:'hub',target:'ring90',relation:'contradicts'});
 const original=JSON.stringify(graph);
 const view=M.visible(graph,{selected:'hub',limit:10,relation:'contradiction'});
 assert.ok(view.nodes.some(n=>n.id==='ring90'));
 assert.deepEqual(view.edges.map(e=>e.id),['opposition']);
 assert.equal(view.selection.totalNeighbors,41);
 assert.equal(view.selection.eligibleNeighbors,1);
 assert.equal(view.selection.visibleNeighbors,1);
 assert.equal(JSON.stringify(graph),original);
});

test('selecting a specific relationship keeps both endpoints within a limited view',()=>{
 const graph=hubGraph(100,20);
 const view=M.visible(graph,{selected:'hub',edge:'spoke99',limit:10});
 assert.ok(view.nodes.some(n=>n.id==='leaf99'));
 assert.ok(view.edges.some(e=>e.id==='spoke99'));
 assert.equal(view.nodes.length,10);
});

test('an unselected overview gives displayed hubs a real neighbor without dropping protected ideas',()=>{
 const graph=hubGraph(34,565);
 graph.edges.unshift(...Array.from({length:400},(_,i)=>({id:'extra'+i,source:'ring0',target:'ring1',relation:'supports'})));
 const original=JSON.stringify(graph);
 const view=M.visible(graph,{hubs:['hub'],limit:60,pins:['ring564'],path:['ring563']});
 assert.ok(view.nodes.some(n=>n.id==='hub'));
 assert.ok(view.nodes.some(n=>n.id==='ring564'));
 assert.ok(view.nodes.some(n=>n.id==='ring563'));
 assert.ok(view.edges.some(e=>e.source==='hub'||e.target==='hub'));
 assert.ok(view.edges.some(e=>e.source.startsWith('ring')));
 assert.equal(view.nodes.length,60);
 assert.equal(view.edges.length,M.MAX_EDGES);
 assert.equal(JSON.stringify(graph),original);
 const filtered=M.visible(graph,{hubs:['hub'],limit:60,relation:'contradiction'});
 assert.equal(filtered.edges.length,0);
});

test('neighbor degree agrees with hub ranking for reciprocal, repeated, self and dangling edges',()=>{
 const graph={nodes:[{id:'a',label:'A'},{id:'b',label:'B'}],edges:[
  {id:'1',source:'a',target:'b'},
  {id:'2',source:'b',target:'a'},
  {id:'3',source:'a',target:'b'},
  {id:'self',source:'a',target:'a'},
  {id:'dangling',source:'a',target:'missing'}
 ]};
 const view=M.visible(graph,{selected:'a'});
 assert.equal(view.degree.get('a'),1);
 assert.equal(view.selection.totalNeighbors,1);
 assert.equal(view.selection.visibleNeighbors,1);
 assert.equal(view.selection.totalEdges,4);
 assert.equal(view.selection.visibleEdges,4);
 assert.ok(!view.edges.some(e=>e.id==='dangling'));
});
