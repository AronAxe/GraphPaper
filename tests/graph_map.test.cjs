const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../ui/graph_map_model.js');

function fixture(count=492,communities=12){
 const nodes=Array.from({length:count},(_,i)=>({id:'n'+i,label:i===0?'Bibliography excerpt':`Research idea ${i}`,kind:i%41===0?'source':'concept',community:i%communities,description:`Stored explanation of research idea ${i}.`,source_ids:['S'+(i%12)]}));
 const edges=nodes.flatMap((n,i)=>[{id:'within'+i,source:n.id,target:'n'+((i+communities)%count),relation:'supports'},...(i%7===0?[{id:'across'+i,source:n.id,target:'n'+((i+1)%count),relation:'questions'}]:[])]);
 const sources=Array.from({length:12},(_,i)=>({id:'S'+i,title:`Article ${i}: a complete descriptive research title`,text:`The stored source excerpt explains study ${i}.`,role:'evidence',enabled:true}));
 return {graph:{nodes,edges},sources,research:{records:[]}};
}
function assertTree(model,expected){
 const leaves=[],seen=new Set();
 function visit(id,parent=null){
  assert.ok(!seen.has(id),'A group must occur only once in the tree');seen.add(id);
  const group=model.groups[id];assert.ok(group);assert.equal(group.parent,parent);
  assert.ok(group.children.length<=8);assert.ok(group.leafIds.length<=12);
  assert.ok(!(group.children.length&&group.leafIds.length));
  assert.equal(new Set(group.nodeIds).size,group.nodeIds.length);
  if(group.children.length){
   const childMembers=group.children.flatMap(child=>model.groups[child].nodeIds);
   assert.equal(new Set(childMembers).size,childMembers.length,'Sibling groups must not duplicate ideas');
   assert.deepEqual([...childMembers].sort(),[...group.nodeIds].sort());
   for(const child of group.children)visit(child,id);
  }else{assert.deepEqual([...group.leafIds].sort(),[...group.nodeIds].sort());leaves.push(...group.leafIds);}
 }
 visit(model.root);
 assert.deepEqual(leaves.sort(),[...expected].sort());
 for(const id of expected)assert.ok(model.groups[model.nodeGroups[id]].leafIds.includes(id));
}

test('a dense research graph opens as bounded expandable groups, with every saved idea reachable',()=>{
 const project=fixture(),before=JSON.stringify(project),model=M.build(project);
 assertTree(model,project.graph.nodes.map(n=>n.id));
 assert.ok(model.groups[model.root].children.length>=2);
 assert.equal(model.counts.nodes,492);assert.equal(model.counts.edges,project.graph.edges.length);
 assert.equal(JSON.stringify(project),before,'Building a view must not alter stored graph or source content');
});

test('one giant community and many disconnected communities remain expandable rather than collapsing or dropping nodes',()=>{
 for(const communities of [1,113]){
  const project=fixture(113,communities);if(communities===113)project.graph.edges=[];
  assertTree(M.build(project),project.graph.nodes.map(n=>n.id));
 }
});

test('group naming uses actual descriptive ideas instead of generic bibliography hubs',()=>{
 const project=fixture(40,2);project.graph.nodes.forEach(n=>{n.community=0;n.description='';});
 project.graph.nodes[1].label='AI moral patienthood';project.graph.nodes[1].description='Stored note about criteria for moral consideration.';
 project.graph.edges=project.graph.nodes.slice(1).map(n=>({id:'e'+n.id,source:'n0',target:n.id,relation:'cites'}));
 const model=M.build(project);
 for(const group of Object.values(model.groups)){
  if(group.id===model.root||!group.nodeIds.some(id=>id!=='n0'))continue;
  assert.notEqual(group.title,'Bibliography excerpt');
  assert.ok(group.nodeIds.some(id=>model.nodes[id].label===group.title));
  assert.ok(group.descriptionKind==='note'||group.description.startsWith('Includes:'));
 }
});

test('topic titles favor semantic ideas over high-degree source article hubs',()=>{
 const nodes=Array.from({length:30},(_,i)=>({id:'n'+i,community:Math.floor(i/15),kind:i%15===0?'source':'concept',label:i%15===0?'Synthetic study with a long full article title '+i:'Meaningful idea '+i,description:'Saved explanation '+i}));
 const edges=nodes.filter((_,i)=>i%15!==0).map(n=>({id:'e'+n.id,source:'n'+(Math.floor(Number(n.id.slice(1))/15)*15),target:n.id,relation:'cites'}));
 const model=M.build({graph:{nodes,edges}});
 for(const group of Object.values(model.groups)){
  if(!group.nodeIds.some(id=>model.nodes[id].kind!=='source'))continue;
  assert.notEqual(model.nodes[group.representativeId].kind,'source','Source article hubs must not name topics when meaningful idea labels are available');
 }
 const sourceOnly=M.build({graph:{nodes:[{id:'s',kind:'source',label:'The exact stored article title'}],edges:[]}});
 assert.equal(sourceOnly.groups.root.representativeId,'s','Source titles remain a valid fallback for source-only material');
});

test('sibling topic titles use distinct stored ideas and remain stable when repeated labels occur',()=>{
 const nodes=Array.from({length:26},(_,i)=>({id:'n'+i,community:Math.floor(i/13),kind:'concept',label:i%13===0?'Shared theory':'Alternative explanation '+(i%13),description:'Exact stored note '+i}));
 const edges=nodes.filter((_,i)=>i%13!==0).map(n=>({id:'e'+n.id,source:'n'+(Math.floor(Number(n.id.slice(1))/13)*13),target:n.id,relation:'supports'}));
 const project={graph:{nodes,edges}},model=M.build(project);
 for(const group of Object.values(model.groups)){
  const children=group.children.map(id=>model.groups[id]);
  assert.equal(new Set(children.map(c=>c.title.toLowerCase())).size,children.length,'Sibling cards must be distinguishable');
  for(const child of children){
   assert.equal(child.title,model.nodes[child.representativeId].label,'Use a real alternative label when available');
   assert.equal(child.description,model.nodes[child.representativeId].description,'The displayed note must belong to the displayed representative');
  }
 }
 assert.deepEqual(M.build({graph:{nodes:[...nodes].reverse(),edges:[...edges].reverse()}}),model);
 const repeated=M.build({graph:{nodes:nodes.map(n=>({...n,label:'Repeated concept'})),edges}});
 const titles=repeated.roots.map(g=>g.title);
 assert.equal(new Set(titles).size,titles.length);
 assert.ok(titles.some(title=>title.startsWith('Repeated concept — group ')),'Identical stored labels get an explicit group suffix, never an invented theme');
});

test('article cards preserve full scholarly titles and distinguish abstracts, excerpts and absent text',()=>{
 const title='Full scholarly title '.repeat(20);
 const abstract='Actual provider abstract describes the article. '.repeat(40).trim();
 const project={graph:{nodes:[],edges:[]},sources:[
  {id:'S1',title:'short file name',text:'Downloaded text',scholarly:{title,year:2026,authors:[{family:'Smith',given:'Alice'}]}},
  {id:'S2',title:'Uploaded essay',text:'An exact uploaded excerpt with useful details.'},
  {id:'S3',title:'Metadata only',text:''},
  {id:'S4',title:'Imported abstract',text:'An abstract saved directly as source material.',scholarly:{content_scope:'abstract'}}
 ],research:{records:[{id:'r1',source_id:'S1',abstract,metadata:{title}}]}};
 const model=M.build(project);
 assert.equal(model.sourceById.S1.title,title.trim());
 assert.equal(model.sourceById.S1.description,abstract,'Reading view must retain the full stored abstract, even when cards use shorter previews');
 assert.equal(model.sourceById.S1.descriptionKind,'abstract');
 assert.equal(model.sourceById.S1.author,'Alice Smith');assert.equal(model.sourceById.S1.published,'2026');
 assert.equal(model.sourceById.S2.description,project.sources[1].text);assert.equal(model.sourceById.S2.descriptionKind,'excerpt');
 assert.equal(model.sourceById.S3.descriptionKind,'none');
 assert.equal(model.sourceById.S4.descriptionKind,'abstract');
});

test('source links use explicit node and relationship provenance without inheriting unrelated neighbors',()=>{
 const project={graph:{nodes:[{id:'a',label:'Direct idea',source_ids:['S1']},{id:'b',label:'Evidence idea',evidence:[{source_id:'S2'}]},{id:'c',label:'Edge-supported idea'},{id:'d',label:'Unattributed neighbor'}],edges:[{id:'e',source:'b',target:'c',source_ids:['S3'],relation:'supports'},{id:'u',source:'c',target:'d',relation:'related_to'}]},sources:['S1','S2','S3'].map(id=>({id,title:id,text:'Stored source.'}))};
 const model=M.build(project);
 assert.deepEqual(model.sourceById.S1.nodeIds,['a']);assert.deepEqual(model.sourceById.S2.nodeIds,['b']);
 assert.deepEqual(model.sourceById.S3.nodeIds,['b','c']);
 assert.ok(!model.sources.some(s=>s.nodeIds.includes('d')));
});

test('group connection counts are exact, directional relationships retain their saved IDs and wording',()=>{
 const project=fixture(30,2);project.graph.edges=[
  {id:'inside',source:'n0',target:'n2',relation:'supports'},
  {id:'cross1',source:'n0',target:'n1',relation:'contradicts'},
  {id:'cross2',source:'n1',target:'n0',relation:'questions'},
  {id:'invalid',source:'n0',target:'missing',relation:'supports'}
 ];
 const model=M.build(project),a=model.groups[model.root].children.find(id=>model.groups[id].nodeIds.includes('n0'));
 const peers=M.connections(model,a);
 assert.equal(peers.length,1);assert.equal(peers[0].count,2);
 assert.deepEqual(peers[0].edges.map(e=>e.id).sort(),['cross1','cross2']);
 assert.deepEqual(peers[0].edges.find(e=>e.id==='cross2'),project.graph.edges[2]);
 assert.equal(model.groups[a].internalEdges,1);assert.equal(model.groups[a].crossEdges,2);
 assert.equal(model.counts.edges,3);
});

test('full graph and source search returns hidden descriptions with a real breadcrumb route',()=>{
 const project=fixture();project.graph.nodes[491].description='A singular hidden zygomatic insight.';
 const model=M.build(project),hit=M.search(model,'zygomatic').find(x=>x.type==='node');
 assert.equal(hit.id,'n491');assert.equal(hit.groupId,model.nodeGroups.n491);
 const path=M.path(model,hit.groupId);assert.equal(path[0].id,model.root);assert.equal(path.at(-1).id,hit.groupId);
 assert.ok(M.search(model,'Article 11').some(x=>x.type==='source'&&x.id==='S11'));
});

test('hierarchy, labels and source mappings remain deterministic when input order changes',()=>{
 const project=fixture(),reordered=JSON.parse(JSON.stringify(project));
 reordered.graph.nodes.reverse();reordered.graph.edges.reverse();reordered.sources.reverse();
 assert.deepEqual(M.build(reordered),M.build(project));
});

test('empty data and hostile-looking IDs stay safe and do not invent content',()=>{
 const empty=M.build({});assertTree(empty,[]);assert.deepEqual(M.search(empty,'missing'),[]);
 const ids=['__proto__','constructor','toString','<script>alert(1)</script>'];
 const model=M.build({graph:{nodes:ids.map(id=>({id,label:id})),edges:[]},sources:[{id:'__proto__',title:'Exact title',text:''}]});
 assertTree(model,ids);assert.equal(model.sourceById.__proto__.title,'Exact title');
 assert.equal(Object.getPrototypeOf(model.nodes),null);assert.equal(Object.getPrototypeOf(model.groups),null);
});

test('the maximum supported graph can be organized locally within an interactive budget',()=>{
 const project=fixture(5000,100);project.graph.edges=Array.from({length:20000},(_,i)=>({id:'e'+i,source:'n'+(i%5000),target:'n'+((i*37+101)%5000),relation:'related_to'}));
 const start=performance.now(),model=M.build(project),elapsed=performance.now()-start;
 assertTree(model,project.graph.nodes.map(n=>n.id));
 assert.ok(elapsed<3000,`Organizing 5000 nodes took ${elapsed.toFixed(0)}ms`);
});
test('article previews use a published description or a contiguous prose block rather than flattening the page',()=>{
 const standfirst='How training shapes replies about an AI system’s own awareness, and why those replies need independent checks.';
 const paragraph='A report can look persuasive even when the procedure has shaped the answer in advance. The wording alone cannot distinguish the competing explanations.';
 const content=['How to interpret machine self-reports','Caption: An illustration of the test apparatus.','In this article','First steps','The examiner changes','What does this prove?',paragraph,'Final discussion'].join('\n');
 const source={kind:'url',title:'How to interpret machine self-reports',text:content};
 assert.deepEqual(M.sourcePreview({...source,web_description:standfirst}),{description:standfirst,descriptionKind:'publisher'});
 assert.deepEqual(M.sourcePreview(source),{description:paragraph,descriptionKind:'excerpt'});
 assert.deepEqual(M.sourcePreview({...source,text:content.replaceAll('\n',' ')}),{description:'',descriptionKind:'none'});
 const long=Array.from({length:15},(_,i)=>'Sentence '+i+' describes the operation in a way that could actually be checked.').join(' ');
 const excerpt=M.sourcePreview({title:'Different source',text:long}).description;
 assert.ok(excerpt.length<620&&excerpt.endsWith('.')&&long.startsWith(excerpt));
});

test('article starting material comes from the chosen branch or node and its enabled sources',()=>{
 const sources=[
  {id:'web',title:'Original article',text:'This is a body paragraph on AI self-reports.'},
  {id:'different',title:'Other reading',text:'This note covers a different investigation entirely.'},
  {id:'off',title:'Archived',text:'This is archived material from an earlier project.',enabled:false},
  {id:'voice',title:'Voice sample',text:'This material is an example of the writing voice.',role:'voice'}
 ];
 const graph={nodes:[
  {id:'x',label:'Can a model report its own awareness?',description:'A testable question.',source_ids:['web','off','voice']},
  {id:'y',label:'Unrelated material',source_ids:['different']},
 ],edges:[{id:'review',source:'y',target:'x',relation:'questions',description:'An existing relationship.'}]};
 const model=M.build({sources,graph});
 assert.deepEqual(M.writingScope(model,'node','x'),{title:graph.nodes[0].label,nodeIds:['x'],sourceIds:['web'],available:1});
 assert.equal(M.writingScope(model,'node','x',['x']),null);
 assert.equal(M.writingScope(model,'source','voice'),null);
 assert.equal(M.trace(model,['x','y'])[0].links[0].forward,false);
 assert.equal(M.trace(model,['x','y'])[0].links[0].description,graph.edges[0].description);
});
