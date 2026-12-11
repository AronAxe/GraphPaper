/* Local, read-only navigation over saved graph communities and source material.
 * Group labels quote existing ideas; previews are stored notes, abstracts or
 * explicitly labelled excerpts. No model request or inferred source link. */
(function(root,factory){
 const api=factory();
 if(typeof module==='object'&&module.exports)module.exports=api;
 else root.GraphMap=api;
})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const MAX_GROUPS=8,MAX_IDEAS=12;
 const dictionary=()=>Object.create(null);
 const list=value=>Array.isArray(value)?value:[];
 const text=value=>typeof value==='string'?value:typeof value==='number'?String(value):'';
 const compare=(a,b)=>a<b?-1:a>b?1:0;
 const clean=value=>text(value).replace(/\s+/g,' ').trim();
 const preview=(value,length=900)=>{const s=clean(value);return s.length>length?s.slice(0,length).replace(/\s+\S*$/,'')+'…':s;};
 const searchable=value=>clean(value).normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
 const generic=value=>/^(?:bibliograph|reference list|source document|source excerpt|metadata|untitled\b|node[\s\d_-]*$)/i.test(clean(value));
 function fingerprint(ids){
  let a=2166136261,b=3339675911;
  for(const id of ids){const s=id.length+':'+id+';';for(let i=0;i<s.length;i++){a=Math.imul(a^s.charCodeAt(i),16777619);b=Math.imul(b^s.charCodeAt(i),2246822519);}}
  return (a>>>0).toString(36)+(b>>>0).toString(36);
 }
 function path(model,id){
  const result=[],seen=new Set();
  while(model.groups[id]&&!seen.has(id)){seen.add(id);const group=model.groups[id];result.push(group);id=group.parent;}
  return result.reverse();
 }
 const tocLine=/^(?:in this article|(?:table of )?contents|on this page|jump to)\s*:?\s*$/i;
 const frontLine=/^(?:#{1,6}\s|[>*]\s|!\[|\[\d+\]|(?:figure|fig\.|table|caption)\s+\d|(?:image|illustration|caption|title|authors?|doi|url|source|published|journal)\s*:|(?:read\d*|reading time):|by\s+.{1,55}$)/i;
 const sentenceSegmenter=typeof Intl.Segmenter==='function'?new Intl.Segmenter('en',{granularity:'sentence'}):null;
 function completeExcerpt(block,limit=620){
  if(block.length<=limit)return block;
  let end=0;
  if(sentenceSegmenter){
   for(const {index,segment} of sentenceSegmenter.segment(block)){
    const next=index+segment.trimEnd().length;
    if(next>limit)break;
    end=next;
   }
  }else{
   for(const match of block.slice(0,limit).matchAll(/[.!?](?=\s|$)/g))end=match.index+1;
  }
  return end?block.slice(0,end):'';
 }
 function sourcePreview(source,record){
  const abstract=text(record?.abstract).trim();
  if(abstract)return {description:abstract,descriptionKind:'abstract'};
  const raw=text(source.text).trim(),none={description:'',descriptionKind:'none'};
  if(source.scholarly?.content_scope==='abstract'&&raw)return {description:raw,descriptionKind:'abstract'};
  const description=text(source.web_description).trim();
  if(description)return {description,descriptionKind:'publisher'};
  if(!raw)return none;
  const title=clean(source.scholarly?.title||source.title);
  const lines=raw.split(/\r?\n/),web=/^(?:url|web|html|htm)$/i.test(source.kind||'');
  const toc=lines.findIndex((line,i)=>i<48&&tocLine.test(line.trim()));
  // Old HTML imports may have placed the navigation and figure caption at the
  // top. Examine whole blocks only. Never pass a run of nav text off as a quote.
  if(web&&toc<0&&/\b(?:In this article|Table of contents)\b/.test(raw.slice(0,1200)))return none;
  const blocks=(toc>=0||web?lines.slice(toc+1):raw.split(/\n\s*\n/)).slice(0,90);
  for(const block of blocks){
   const candidate=block.trim();
   if(!candidate||clean(candidate)===title||tocLine.test(candidate)||frontLine.test(candidate))continue;
   if(toc>=0&&clean(candidate).length<120)continue;
   if(!/[.!?][”’"')\]]*$/.test(candidate)||clean(candidate).split(' ').length<(toc>=0?16:6))continue;
   const excerpt=completeExcerpt(candidate);
   if(excerpt)return {description:excerpt,descriptionKind:'excerpt'};
  }
  return none;
 }
 function provenance(item){
  return [...new Set([...list(item.source_ids).map(text),...list(item.evidence).map(e=>text(e?.source_id))].filter(Boolean))];
 }

 // Split units by bounded graph-region growth. Existing communities remain
 // intact when they are packaged into a broader collection; expanding that
 // collection exposes those communities again. A single huge community gets
 // smaller connection-based neighborhoods rather than one giant pile.
 function divideUnits(units,adjacency){
  if(units.length<=MAX_GROUPS)return units;
  units=units.map(ids=>ids.slice().sort(compare)).sort((a,b)=>compare(a[0],b[0]));
  const total=units.reduce((sum,u)=>sum+u.length,0),k=Math.min(MAX_GROUPS,Math.max(2,Math.ceil(total/MAX_IDEAS))),owner=new Map();
  units.forEach((unit,i)=>unit.forEach(id=>owner.set(id,i)));
  const links=units.map(()=>new Map());
  for(let i=0;i<units.length;i++)for(const id of units[i])for(const next of adjacency.get(id)||[]){const j=owner.get(next);if(j!==undefined&&j!==i)links[i].set(j,(links[i].get(j)||0)+1);}
  const degree=links.map(m=>[...m.values()].reduce((a,b)=>a+b,0));
  const order=units.map((_,i)=>i).sort((a,b)=>degree[b]-degree[a]||units[b].length-units[a].length||compare(units[a][0],units[b][0]));
  const priority=new Map(order.map((unit,rank)=>[unit,rank]));
  const distance=Array(units.length).fill(Infinity),seeds=[];
  while(seeds.length<k){
   const chosen=seeds.length?order.filter(i=>!seeds.includes(i)).sort((a,b)=>distance[b]===distance[a]?priority.get(a)-priority.get(b):distance[b]>distance[a]?1:-1)[0]:order[0];
   seeds.push(chosen);
   const queue=[chosen],local=new Map([[chosen,0]]);
   for(let q=0;q<queue.length;q++){const i=queue[q],d=local.get(i);distance[i]=Math.min(distance[i],d);for(const j of links[i].keys())if(!local.has(j)){local.set(j,d+1);queue.push(j);}}
  }
  const assigned=new Map(),buckets=seeds.map(seed=>({members:[seed],size:units[seed].length,cap:Math.max(Math.ceil(total/k),units[seed].length),queue:[seed],cursor:0}));
  seeds.forEach((seed,i)=>assigned.set(seed,i));
  let progressed=true;
  while(progressed){
   progressed=false;
   for(let b=0;b<buckets.length;b++){
    const bucket=buckets[b];let added=false;
    while(!added&&bucket.cursor<bucket.queue.length){
     const from=bucket.queue[bucket.cursor++];
     const choices=[...links[from].keys()].sort((a,c)=>links[from].get(c)-links[from].get(a)||compare(units[a][0],units[c][0]));
     for(const candidate of choices){
      if(assigned.has(candidate)||bucket.size+units[candidate].length>bucket.cap)continue;
      assigned.set(candidate,b);bucket.members.push(candidate);bucket.size+=units[candidate].length;bucket.queue.push(candidate);added=true;progressed=true;
     }
    }
   }
  }
  for(const candidate of order){
   if(assigned.has(candidate))continue;
   const weight=units[candidate].length,scores=buckets.map(()=>0);
   for(const [neighbor,count] of links[candidate])if(assigned.has(neighbor))scores[assigned.get(neighbor)]+=count;
   let eligible=buckets.map((_,i)=>i).filter(i=>buckets[i].size+weight<=buckets[i].cap);
   if(!eligible.length)eligible=buckets.map((_,i)=>i);
   eligible.sort((a,b)=>scores[b]-scores[a]||buckets[a].size-buckets[b].size||a-b);
   const b=eligible[0];assigned.set(candidate,b);buckets[b].members.push(candidate);buckets[b].size+=weight;
  }
  return buckets.map(b=>b.members.flatMap(i=>units[i]).sort(compare));
 }
 function components(ids,adjacency){
  const unseen=new Set(ids),result=[];
  for(const start of ids){
   if(!unseen.delete(start))continue;
   const part=[start];
   for(let i=0;i<part.length;i++)for(const next of adjacency.get(part[i])||[])if(unseen.delete(next))part.push(next);
   result.push(part.sort(compare));
  }
  return result;
 }
 function build(project={}){
  const nodes=dictionary(),groups=dictionary(),nodeGroups=dictionary(),nodeSources=dictionary(),sourceById=dictionary();
  const groupRanks=new Map();
  for(const node of list(project.graph?.nodes).slice().sort((a,b)=>compare(text(a?.id),text(b?.id)))){
   if(!node||node.id===undefined||node.id===null)continue;
   const id=text(node.id);nodes[id]={...node,id,label:text(node.label)||id,description:text(node.description)};
  }
  const ids=Object.keys(nodes).sort(compare);
  const edges=list(project.graph?.edges).filter(e=>e&&Object.hasOwn(nodes,text(e.source))&&Object.hasOwn(nodes,text(e.target))).map(e=>({...e,source:text(e.source),target:text(e.target)}));
  edges.sort((a,b)=>compare(a.source,b.source)||compare(a.target,b.target)||compare(text(a.relation),text(b.relation))||compare(text(a.id),text(b.id)));
  const adjacency=new Map(ids.map(id=>[id,new Set()]));
  for(const edge of edges)if(edge.source!==edge.target){adjacency.get(edge.source).add(edge.target);adjacency.get(edge.target).add(edge.source);}
  // Sorted neighbor traversal makes region growth independent of import order.
  for(const [id,neighbors] of adjacency)adjacency.set(id,new Set([...neighbors].sort(compare)));
  const records=new Map();
  for(const record of list(project.research?.records).slice().sort((a,b)=>compare(text(a.id),text(b.id))))if(record?.source_id&&(!records.has(record.source_id)||(!records.get(record.source_id).abstract&&record.abstract)))records.set(record.source_id,record);
  const sources=list(project.sources).filter(s=>s&&s.id!==undefined&&s.id!==null).map(source=>{
   const id=text(source.id),record=records.get(id),metadata=source.scholarly||record?.metadata||{};
   const authors=list(metadata.authors).map(a=>clean(a.literal||[a.given,a.family].filter(Boolean).join(' '))).filter(Boolean);
   const card={id,title:clean(metadata.title||source.title)||id,author:clean(source.author)||authors.slice(0,4).join(', ')+(authors.length>4?', et al.':''),published:clean(source.published)||text(metadata.year),role:source.role||'evidence',enabled:source.enabled!==false,url:text(source.url||metadata.url),...sourcePreview(source,record),nodeIds:[],groupIds:[]};
   sourceById[id]=card;return card;
  }).sort((a,b)=>compare(a.title.toLowerCase(),b.title.toLowerCase())||compare(a.id,b.id));
  const sourceSets=new Map(ids.map(id=>[id,new Set(provenance(nodes[id]).filter(sid=>Object.hasOwn(sourceById,sid)))]));
  for(const edge of edges)for(const sid of provenance(edge))if(Object.hasOwn(sourceById,sid)){sourceSets.get(edge.source).add(sid);sourceSets.get(edge.target).add(sid);}
  for(const id of ids){nodeSources[id]=[...sourceSets.get(id)].sort(compare);for(const sid of nodeSources[id])sourceById[sid].nodeIds.push(id);}
  function ranked(members){
   const inside=new Set(members);
   const score=id=>{
    const node=nodes[id],degree=[...adjacency.get(id)].filter(other=>inside.has(other)).length;
    // Topics should describe ideas, not just repeat their highly connected
    // article hubs. Full article titles have their own source index. Rank
    // meaningful semantic labels first, then use degree within that tier.
    const source=/^(?:source|document|article|paper|reference)$/i.test(node.kind||'');
    return (generic(node.label)?-10000:source?0:1000)+Math.min(degree,32)*2+(node.description.trim()?3:0)+(/^(?:theme|topic|claim|question|argument)$/i.test(node.kind||'')?2:0);
   };
   const scored=new Map(members.map(id=>[id,score(id)]));
   return members.slice().sort((a,b)=>scored.get(b)-scored.get(a)||compare(nodes[a].label.toLowerCase(),nodes[b].label.toLowerCase())||compare(a,b));
  }
  function partition(members){
   const communities=new Map();
   for(const id of members){const key=text(nodes[id].community??0);if(!communities.has(key))communities.set(key,[]);communities.get(key).push(id);}
   if(communities.size>1)return {units:divideUnits([...communities.values()],adjacency),method:communities.size<=MAX_GROUPS?'communities':'collections'};
   const separate=components(members,adjacency);
   if(separate.length>1)return {units:divideUnits(separate,adjacency),method:'collections'};
   return {units:divideUnits(members.map(id=>[id]),adjacency),method:'neighborhoods'};
  }
  function distinguishSiblings(children){
   const ordered=children.slice().sort((a,b)=>compare(groups[a].title.toLowerCase(),groups[b].title.toLowerCase())||compare(a,b));
   const titleKey=nid=>clean(nodes[nid].label).toLowerCase();
   if(new Set(ordered.map(id=>clean(groups[id].title).toLowerCase())).size===ordered.length)return;
   const options=new Map(ordered.map(id=>{
    const rank=groupRanks.get(id),meaningful=rank.filter(nid=>!generic(nodes[nid].label)),seen=new Set();
    return [id,(meaningful.length?meaningful:rank).filter(nid=>{const key=titleKey(nid);if(seen.has(key))return false;seen.add(key);return true;})];
   }));
   const owner=new Map(),choice=new Map();
   // At most eight siblings: matching stored labels avoids greedy duplicate
   // suffixes when an earlier sibling can use another equally real idea.
   function assign(id,visited){
    for(const nid of options.get(id)){
     const key=titleKey(nid);if(visited.has(key))continue;visited.add(key);
     const previous=owner.get(key);
     if(previous===undefined||assign(previous,visited)){owner.set(key,id);choice.set(id,nid);return true;}
    }
    return false;
   }
   for(const id of ordered)assign(id,new Set());
   const used=new Set([...choice.values()].map(titleKey));
   for(const id of ordered){
    const group=groups[id],nid=choice.get(id);
    if(nid!==undefined){
     const representative=nodes[nid];group.representativeId=nid;group.title=representative.label;
     group.keyIdeas=[...new Set([representative.label,...group.keyIdeas])].slice(0,4);
     group.description=representative.description.trim()?preview(representative.description,320):'Includes: '+group.keyIdeas.join(' · ');
     group.descriptionKind=representative.description.trim()?'note':'contents';
    }else{
     const original=group.title;let number=2;
     do{group.title=original+' — group '+number++;}while(used.has(clean(group.title).toLowerCase()));
     used.add(clean(group.title).toLowerCase());
    }
   }
  }
  function create(members,parent=null){
   members=members.slice().sort(compare);
   const id=parent===null?'root':'group_'+fingerprint(members),rank=ranked(members),representative=nodes[rank[0]];
   const keyIdeas=[...new Set(rank.filter(nid=>!generic(nodes[nid].label)).map(nid=>nodes[nid].label))].slice(0,4);
   if(!keyIdeas.length&&representative)keyIdeas.push(representative.label);
   const group={id,parent,title:parent===null?(project.mode==='fiction'?'Your story material':'Your research'):representative?.label||'Ideas',description:representative?.description.trim()?preview(representative.description,320):keyIdeas.length?'Includes: '+keyIdeas.join(' · '):'',descriptionKind:representative?.description.trim()?'note':keyIdeas.length?'contents':'empty',representativeId:representative?.id||null,keyIdeas,nodeIds:members,children:[],leafIds:[],sourceIds:[...new Set(members.flatMap(nid=>nodeSources[nid]))].sort(compare),internalEdges:0,crossEdges:0,method:'ideas'};
   groups[id]=group;groupRanks.set(id,rank);
   if(members.length<=MAX_IDEAS){group.leafIds=members.slice().sort((a,b)=>compare(nodes[a].label.toLowerCase(),nodes[b].label.toLowerCase())||compare(a,b));for(const nid of members)nodeGroups[nid]=id;}
   else{
    const split=partition(members);group.method=split.method;
    group.children=split.units.map(unit=>create(unit,id));
    distinguishSiblings(group.children);
    group.children.sort((a,b)=>compare(groups[a].title.toLowerCase(),groups[b].title.toLowerCase())||compare(a,b));
   }
   return id;
  }
  const incident=dictionary();
  for(const id of ids)incident[id]=[];
  for(const edge of edges){incident[edge.source].push(edge);if(edge.source!==edge.target)incident[edge.target].push(edge);}
  const root=create(ids),model={root,roots:[],groups,nodes,edges,incident,nodeGroups,nodeSources,sources,sourceById,counts:{nodes:ids.length,edges:edges.length,sources:sources.length},limits:{groups:MAX_GROUPS,ideas:MAX_IDEAS}};
  for(const [id,title] of Object.entries(project.graph_topic_titles||{})){
   const group=groups[id],label=clean(title);
   if(group?.parent&&label){group.suggestedTitle=group.title;group.title=label;}
  }
  model.roots=groups[root].children.map(id=>groups[id]);
  const chains=new Map(ids.map(id=>[id,path(model,nodeGroups[id]).map(group=>group.id)]));
  for(const edge of edges){
   const a=chains.get(edge.source),b=chains.get(edge.target);let common=0;
   while(common<a.length&&common<b.length&&a[common]===b[common]){groups[a[common]].internalEdges++;common++;}
   for(const gid of a.slice(common))groups[gid].crossEdges++;
   for(const gid of b.slice(common))groups[gid].crossEdges++;
  }
  for(const source of sources)source.groupIds=[...new Set(source.nodeIds.map(id=>nodeGroups[id]))].sort(compare);
  return model;
 }
 function search(model,query){
  const terms=searchable(query).split(' ').filter(Boolean);if(!terms.length)return [];
  const results=[];
  const add=(type,id,title,description,groupId,extra='')=>{
   const label=searchable(title),body=searchable([description,extra].join(' ')),combined=label+' '+body;
   if(!terms.every(term=>combined.includes(term)))return;
   results.push({type,id,title,description,groupId,_rank:terms.every(t=>label.includes(t))?label===terms.join(' ')?3:2:1});
  };
  for(const node of Object.values(model.nodes))add('node',node.id,node.label,node.description,model.nodeGroups[node.id],node.kind);
  for(const source of model.sources)add('source',source.id,source.title,source.description,source.groupIds[0]||null,source.author+' '+source.published);
  for(const group of Object.values(model.groups))if(group.id!==model.root)add('group',group.id,group.title,group.description,group.id,group.keyIdeas.join(' '));
  results.sort((a,b)=>b._rank-a._rank||compare(a.type,b.type)||compare(a.title.toLowerCase(),b.title.toLowerCase())||compare(a.id,b.id));
  return results.map(({_rank,...item})=>item);
 }
 function connections(model,groupId){
  const group=model.groups[groupId];if(!group)return [];
  const inside=new Set(group.nodeIds),ownPath=path(model,groupId).map(g=>g.id),peers=new Map(),outsideGroups=new Map();
  function destination(id){
   if(outsideGroups.has(id))return outsideGroups.get(id);
   const chain=path(model,model.nodeGroups[id]).map(g=>g.id);let i=0;
   while(i<ownPath.length&&i<chain.length&&ownPath[i]===chain[i])i++;
   const found=chain[i]||chain.at(-1);outsideGroups.set(id,found);return found;
  }
  for(const edge of model.edges){
   const from=inside.has(edge.source),to=inside.has(edge.target);if(from===to)continue;
   const id=destination(from?edge.target:edge.source);if(!id)continue;
   if(!peers.has(id))peers.set(id,{groupId:id,title:model.groups[id].title,count:0,edges:[]});
   const peer=peers.get(id);peer.count++;peer.edges.push(edge);
  }
  return [...peers.values()].sort((a,b)=>b.count-a.count||compare(a.title.toLowerCase(),b.title.toLowerCase())||compare(a.groupId,b.groupId));
 }
 function writingScope(model,kind,id,excluded=[]){
  const group=kind==='group'&&model.groups[id],node=kind==='node'&&model.nodes[id],source=kind==='source'&&model.sourceById[id];
  if(!group&&!node&&!source)return null;
  const excludedIds=new Set(excluded),eligible=s=>s?.enabled&&s.role!=='voice';
  if(source&&!eligible(source))return null;
  // One branch or idea is a starting point, not permission to promote every
  // connected claim to evidence. Keep the bounded material the author reviews.
  const original=group?[group.representativeId,...group.nodeIds]:node?[id]:source.nodeIds;
  const available=[...new Set(original)].filter(n=>model.nodes[n]&&!excludedIds.has(n));
  const nodeIds=group||source?available.filter(n=>!/^(?:source|document|article|paper|reference)$/i.test(model.nodes[n].kind||'')):available;
  if(!nodeIds.length&&available.length)nodeIds.push(...available);
  const sourceIds=[...new Set([...(source?[source.id]:[]),...nodeIds.flatMap(n=>model.nodeSources[n])])].filter(s=>eligible(model.sourceById[s]));
  if(!nodeIds.length&&!sourceIds.length)return null;
  return {title:group?.title||node?.label||source.title,nodeIds,sourceIds,available:available.length};
 }
 function trace(model,ids){
  return ids.slice(1).map((id,i)=>{
   const previous=ids[i];
   return {first:model.nodes[previous]?.label||previous,second:model.nodes[id]?.label||id,links:model.edges.filter(e=>(e.source===previous&&e.target===id)||(e.source===id&&e.target===previous)).map(e=>({...e,forward:e.source===previous}))};
  });
 }
 return {MAX_GROUPS,MAX_IDEAS,build,path,search,connections,writingScope,trace,sourcePreview};
});
