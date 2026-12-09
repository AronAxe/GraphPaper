/* Pure, dependency-free spatial graph geometry. Shared by the UI and Node tests. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.GraphMath=api;})(typeof globalThis!=='undefined'?globalThis:this,function(){
 'use strict';
 const MAX_NODES=180,MAX_EDGES=360,LAYOUT_VERSION=2,MIN_ZOOM=.02,MAX_ZOOM=5;
 const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
 const family={support:['supports','support','reinforces','corroborates','backs','supported_by','can_support','seeks_to_support'],contradiction:['contradicts','contradiction','opposes','conflicts_with','challenges','refutes'],citation:['cites','citation','references','quotes','sourced_from','draws_from'],causal:['causes','leads_to','enables','produces','results_in','depends_on','can_produce'],style:['influences_style','style_influence','expresses','uses_style','style'],question:['questions','raises_question','open_question','asks','uncertain','can_question']};
 function relation(value){const r=String(value||'').trim().toLowerCase().replace(/[\s-]+/g,'_');for(const [k,list] of Object.entries(family))if(list.includes(r))return k;return 'association';}
 function kind(value){const k=String(value||'concept').toLowerCase();if(['source','document','paper','article','reference'].includes(k))return 'source';if(['claim','argument','hypothesis','finding'].includes(k))return 'claim';if(['evidence','quote','quotation','data','fact'].includes(k))return 'evidence';if(['theme','topic','concept','idea'].includes(k))return k==='theme'||k==='topic'?'theme':'concept';if(['angle','question','risk','tension','conflict'].includes(k))return 'angle';if(['person','character','organization'].includes(k))return 'character';if(['section','draft','draft_section','scene','event'].includes(k))return 'section';if(['voice','style','habit','rhythm','diction','rule','canon'].includes(k))return 'style';return 'concept';}
 function visible(g,o={}){
  const limit=clamp(Number(o.limit)||60,10,MAX_NODES),search=String(o.search||'').trim().toLowerCase();
  const all=new Map(g.nodes.map(n=>[n.id,n])),degree=new Map(),adj=new Map();
  const validEdges=g.edges.filter(e=>all.has(e.source)&&all.has(e.target));
  for(const e of validEdges){if(e.source===e.target)continue;if(!adj.has(e.source))adj.set(e.source,new Set());if(!adj.has(e.target))adj.set(e.target,new Set());adj.get(e.source).add(e.target);adj.get(e.target).add(e.source);}
  for(const [id,neighbors] of adj)degree.set(id,neighbors.size);
  const selected=all.has(o.selected)?o.selected:null,selectedEdge=o.edge?validEdges.find(e=>e.id===o.edge):null;
  const endpoints=new Set(selectedEdge?[selectedEdge.source,selectedEdge.target]:[]);
  const incident=selected?validEdges.filter(e=>e.source!==e.target&&(e.source===selected||e.target===selected)):[];
  const other=e=>e.source===selected?e.target:e.source;
  const matchesRelation=e=>!o.relation||relation(e.relation)===o.relation;
  const matchingNeighbors=new Set(incident.filter(matchesRelation).map(other));
  const neighborhood=new Set();if(o.focus&&all.has(o.focus)){neighborhood.add(o.focus);let front=[o.focus];for(let i=0;i<(Number(o.hops)||1);i++){const next=[];for(const id of front)for(const n of adj.get(id)||[])if(!neighborhood.has(n)){neighborhood.add(n);next.push(n);}front=next;}}
  const matched=new Set();if(search){for(const n of g.nodes)if([n.label,n.kind,n.description].join(' ').toLowerCase().includes(search))matched.add(n.id);for(const e of validEdges)if([e.relation,e.description].join(' ').toLowerCase().includes(search)){matched.add(e.source);matched.add(e.target);}}
  const path=new Set(o.path||[]),pins=new Set(o.pins||[]),scope=Array.isArray(o.scopeIds)?new Set(o.scopeIds):null;
  let candidates=g.nodes.filter(n=>(!scope||scope.has(n.id))&&(!o.kind||kind(n.kind)===o.kind)&&(!o.focus||neighborhood.has(n.id))&&(!search||matched.has(n.id)));
  // Selecting an idea must retain its connections before filling the remaining
  // overview budget with unrelated, globally well-connected nodes.
  const rank=n=>(n.id===selected?1e9:0)+(endpoints.has(n.id)?1e8:0)+(path.has(n.id)?1e7:0)+(matchingNeighbors.has(n.id)?1e6:0)+(pins.has(n.id)?1e5:0)+(degree.get(n.id)||0);
  candidates.sort((a,b)=>rank(b)-rank(a)||String(a.id).localeCompare(String(b.id)));
  const nodes=candidates.slice(0,limit),ids=new Set(nodes.map(n=>n.id));
  const overviewCoverage=[];
  if(!selected&&Array.isArray(o.hubs)){
   // A ranked hub should not look isolated before it is clicked. Retain one
   // genuine eligible neighbor without displacing paths, pins or other hubs.
   const candidateRank=new Map(candidates.map((n,i)=>[n.id,i]));
   const hubIds=o.hubs.filter(id=>ids.has(id)),protectedIds=new Set([...path,...pins,...hubIds,...endpoints]);
   for(const hub of hubIds){
    const neighbor=e=>e.source===hub?e.target:e.source;
    const incidentLinks=validEdges.filter(e=>e.source!==e.target&&(e.source===hub||e.target===hub)&&matchesRelation(e)&&candidateRank.has(neighbor(e)));
    incidentLinks.sort((a,b)=>candidateRank.get(neighbor(a))-candidateRank.get(neighbor(b)));
    let link=incidentLinks.find(e=>ids.has(neighbor(e)));
    if(!link&&incidentLinks.length){
     let replace=nodes.length-1;while(replace>=0&&protectedIds.has(nodes[replace].id))replace--;
     if(replace>=0){link=incidentLinks[0];ids.delete(nodes[replace].id);nodes[replace]=all.get(neighbor(link));ids.add(neighbor(link));}
    }
    if(link){protectedIds.add(neighbor(link));overviewCoverage.push(link);}
   }
  }
  const links=validEdges.filter(e=>ids.has(e.source)&&ids.has(e.target)&&matchesRelation(e));
  const edgeRank=e=>(e===selectedEdge?100:0)+(selected&&(e.source===selected||e.target===selected)?10:0)+(path.has(e.source)&&path.has(e.target)?1:0);
  links.sort((a,b)=>edgeRank(b)-edgeRank(a));
  // Reserve a real edge for every displayed neighbor. Hundreds of parallel
  // relations to one idea must not consume the cap and hide all other links.
  const edges=[],used=new Set(),covered=new Set();
  const add=e=>{if(edges.length<MAX_EDGES&&!used.has(e)){edges.push(e);used.add(e);}};
  if(selectedEdge&&links.includes(selectedEdge))add(selectedEdge);
  for(const e of overviewCoverage)add(e);
  for(const e of links)if(selected&&e.source!==e.target&&(e.source===selected||e.target===selected)&&!covered.has(other(e))){covered.add(other(e));add(e);}
  for(const e of links)add(e);
  let selection=null;
  if(selected){
   const candidateIds=new Set(candidates.map(n=>n.id));
   const visibleIncident=edges.filter(e=>e.source!==e.target&&(e.source===selected||e.target===selected));
   selection={id:selected,totalNeighbors:adj.get(selected)?.size||0,visibleNeighbors:new Set(visibleIncident.map(other)).size,
    totalEdges:validEdges.filter(e=>e.source===selected||e.target===selected).length,visibleEdges:edges.filter(e=>e.source===selected||e.target===selected).length,
    eligibleNeighbors:candidateIds.has(selected)?new Set(incident.filter(e=>matchesRelation(e)&&candidateIds.has(other(e))).map(other)).size:0};
  }
  return {nodes,edges,degree,matching:candidates.length,availableEdges:links.length,total:g.nodes.length,selection};
 }
 function layout2d(nodes,edges){
  const sorted=nodes.slice().sort((a,b)=>String(a.id).localeCompare(String(b.id))),positions=Object.create(null);
  const communities=new Set(sorted.map(n=>n.community||0)),useCommunity=communities.size>1;
  const groups=new Map();for(const n of sorted){const key=useCommunity?'c'+(n.community||0):kind(n.kind);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(n);}
  const keys=[...groups.keys()].sort(),centers={},ring=keys.length>1?Math.max(180,Math.sqrt(nodes.length)*36):0;
  keys.forEach((key,j)=>{const many=keys.length>8,theta=many?j*2.399963:j*2*Math.PI/keys.length-.5,radius=many?ring*Math.sqrt((j+.5)/keys.length):ring;centers[key]={x:Math.cos(theta)*radius*1.35,y:Math.sin(theta)*radius*.9};groups.get(key).forEach((n,i)=>{const t=i*2.399963,r=55*Math.sqrt(i+1),c=centers[key];positions[n.id]={x:c.x+Math.cos(t)*r,y:c.y+Math.sin(t)*r,z:0};});});
  for(let step=0;step<64;step++){
   const forces=Object.create(null);for(const n of sorted)forces[n.id]={x:-positions[n.id].x*.002,y:-positions[n.id].y*.002};
   for(let i=0;i<sorted.length;i++)for(let j=i+1;j<sorted.length;j++){const a=positions[sorted[i].id],b=positions[sorted[j].id];let dx=a.x-b.x,dy=a.y-b.y,d=Math.max(20,Math.hypot(dx,dy));if(!dx&&!dy)dx=1;const f=Math.min(16,12500/(d*d));forces[sorted[i].id].x+=dx/d*f;forces[sorted[i].id].y+=dy/d*f;forces[sorted[j].id].x-=dx/d*f;forces[sorted[j].id].y-=dy/d*f;}
   for(const e of edges){const a=positions[e.source],b=positions[e.target];if(!a||!b||e.source===e.target)continue;const dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1,f=clamp((d-190)*.006,-1,2);forces[e.source].x+=dx/d*f;forces[e.source].y+=dy/d*f;forces[e.target].x-=dx/d*f;forces[e.target].y-=dy/d*f;}
   for(const n of sorted){positions[n.id].x+=clamp(forces[n.id].x,-6,6);positions[n.id].y+=clamp(forces[n.id].y,-6,6);}
  }
  return positions;
 }
 function layout(nodes,edges,options={}){
  if(options.mode==='2d')return layout2d(nodes,edges);
  const sorted=nodes.slice().sort((a,b)=>String(a.id).localeCompare(String(b.id))),count=sorted.length,positions=Object.create(null);
  if(!count)return positions;
  if(count===1){positions[sorted[0].id]={x:0,y:0,z:0};return positions;}
  const index=new Map(sorted.map((n,i)=>[n.id,i])),groups=new Map(),useCommunity=new Set(sorted.map(n=>n.community||0)).size>1;
  for(let i=0;i<count;i++){const n=sorted[i],key=useCommunity?'c'+(n.community||0):kind(n.kind);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(i);}
  const keys=[...groups.keys()].sort(),radius=Math.max(170,80*Math.cbrt(count));
  const x=new Float64Array(count),y=new Float64Array(count),z=new Float64Array(count),ax=new Float64Array(count),ay=new Float64Array(count),az=new Float64Array(count);
  const vx=new Float64Array(count),vy=new Float64Array(count),vz=new Float64Array(count),fx=new Float64Array(count),fy=new Float64Array(count),fz=new Float64Array(count);
  // Fibonacci directions and staggered radii seed a volume, not a flat ring or
  // hollow shell. Community centers preserve useful neighborhoods in that volume.
  const seed=(i,n,phase,r)=>{const h=1-2*(i+.5)/n,a=i*2.399963229728653+phase,s=Math.sqrt(Math.max(0,1-h*h));const depth=Math.cbrt(((i+1)*.7548776662466927+phase*.137)%1);return {x:Math.cos(a)*s*r*depth,y:h*r*depth,z:Math.sin(a)*s*r*depth};};
  keys.forEach((key,j)=>{
   const members=groups.get(key),center=keys.length===1?{x:0,y:0,z:0}:seed(j,keys.length,.7,radius*.85);
   const localRadius=radius*.9/Math.cbrt(keys.length);
   members.forEach((i,k)=>{const p=members.length===1?{x:0,y:0,z:0}:seed(k,members.length,j*1.17,localRadius);x[i]=center.x+p.x;y[i]=center.y+p.y;z[i]=center.z+p.z;ax[i]=center.x;ay[i]=center.y;az[i]=center.z;});
  });
  // Canonical pairs make placement independent of provider edge order and keep
  // parallel relation labels from giving one pair disproportionate spring force.
  const pairs=[...new Set(edges.flatMap(e=>{const a=index.get(e.source),b=index.get(e.target);return a===undefined||b===undefined||a===b?[]:[Math.min(a,b)*count+Math.max(a,b)];}))].sort((a,b)=>a-b).map(pair=>[Math.floor(pair/count),pair%count]);
  for(let step=0;step<100;step++){
   for(let i=0;i<count;i++){fx[i]=(ax[i]-x[i])*.004-x[i]*.0015;fy[i]=(ay[i]-y[i])*.004-y[i]*.0015;fz[i]=(az[i]-z[i])*.004-z[i]*.0015;}
   for(let i=0;i<count;i++)for(let j=i+1;j<count;j++){
    let dx=x[i]-x[j],dy=y[i]-y[j],dz=z[i]-z[j];if(!dx&&!dy&&!dz)dx=1;
    const d=Math.max(20,Math.hypot(dx,dy,dz)),f=Math.min(16,12500/(d*d))/d;
    fx[i]+=dx*f;fy[i]+=dy*f;fz[i]+=dz*f;fx[j]-=dx*f;fy[j]-=dy*f;fz[j]-=dz*f;
   }
   for(const [a,b] of pairs){const dx=x[b]-x[a],dy=y[b]-y[a],dz=z[b]-z[a],d=Math.hypot(dx,dy,dz)||1,f=(d-140)*.035/d;fx[a]+=dx*f;fy[a]+=dy*f;fz[a]+=dz*f;fx[b]-=dx*f;fy[b]-=dy*f;fz[b]-=dz*f;}
   const maxStep=8*(1-step/100)+.8;
   for(let i=0;i<count;i++){
    vx[i]=(vx[i]+fx[i])*.72;vy[i]=(vy[i]+fy[i])*.72;vz[i]=(vz[i]+fz[i])*.72;
    const speed=Math.hypot(vx[i],vy[i],vz[i]),factor=speed>maxStep?maxStep/speed:1;
    vx[i]*=factor;vy[i]*=factor;vz[i]*=factor;x[i]+=vx[i];y[i]+=vy[i];z[i]+=vz[i];
   }
  }
  const mean=values=>values.reduce((sum,v)=>sum+v,0)/count,cx=mean(x),cy=mean(y),cz=mean(z);
  for(let i=0;i<count;i++)positions[sorted[i].id]={x:x[i]-cx,y:y[i]-cy,z:z[i]-cz};
  return positions;
 }
 const cameraZoom=c=>clamp(Number(c.zoom)||1,MIN_ZOOM,MAX_ZOOM);
 function project(p,c={}){
  const zoom=cameraZoom(c);if(c.mode==='2d')return {x:p.x*zoom+(c.panX||0),y:p.y*zoom+(c.panY||0),z:0,scale:1};
  const cy=Math.cos(c.yaw||0),sy=Math.sin(c.yaw||0),cp=Math.cos(c.pitch||0),sp=Math.sin(c.pitch||0);
  const x=p.x*cy+(p.z||0)*sy,z=-p.x*sy+(p.z||0)*cy,y=p.y*cp-z*sp,depth=p.y*sp+z*cp;
  const scale=clamp(1200/(Math.max(400,1200+depth)),.35,2.5);
  return {x:x*scale*zoom+(c.panX||0),y:y*scale*zoom+(c.panY||0),z:depth,scale};
 }
 function move(p,dx,dy,c={}){const s=project(p,c).scale*cameraZoom(c);dx/=s;dy/=s;if(c.mode==='2d')return {...p,x:p.x+dx,y:p.y+dy};const cy=Math.cos(c.yaw||0),sy=Math.sin(c.yaw||0),cp=Math.cos(c.pitch||0),sp=Math.sin(c.pitch||0);return {x:p.x+dx*cy+dy*sp*sy,y:p.y+dy*cp,z:(p.z||0)+dx*sy-dy*sp*cy};}
 function fit(points,view,width,height,options={}){
  if(!points.length)return {zoom:1,panX:0,panY:0};
  const unit={...view,zoom:1,panX:0,panY:0},projected=points.map(p=>project(p,unit));
  const xs=projected.map(p=>p.x),ys=projected.map(p=>p.y);
  const center=options.center?project(options.center,unit):{x:(Math.min(...xs)+Math.max(...xs))/2,y:(Math.min(...ys)+Math.max(...ys))/2};
  const rx=Math.max(1,...xs.map(x=>Math.abs(x-center.x))),ry=Math.max(1,...ys.map(y=>Math.abs(y-center.y)));
  const availableX=Math.max(1,width/2-(options.paddingX??90)),availableY=Math.max(1,height/2-(options.paddingY??85));
  const zoom=clamp(Math.min(availableX/rx,availableY/ry,options.maxZoom??2),MIN_ZOOM,MAX_ZOOM);
  return {zoom,panX:-center.x*zoom,panY:-center.y*zoom};
 }
 function curve(a,b,index=0){if(Math.hypot(b.x-a.x,b.y-a.y)<1)return {d:`M ${a.x+9} ${a.y-8} C ${a.x+72} ${a.y-74},${a.x-65} ${a.y-74},${a.x-9} ${a.y-8}`,x:a.x,y:a.y-57};const dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy),nx=-dy/d,ny=dx/d,offset=20+index*24,sx=a.x+dx/d*17,sy=a.y+dy/d*17,tx=b.x-dx/d*21,ty=b.y-dy/d*21,cx=(a.x+b.x)/2+nx*offset,cy=(a.y+b.y)/2+ny*offset;return {d:`M ${sx} ${sy} Q ${cx} ${cy} ${tx} ${ty}`,x:(a.x+b.x)/2+nx*offset/2,y:(a.y+b.y)/2+ny*offset/2};}
 return {MAX_NODES,MAX_EDGES,LAYOUT_VERSION,MIN_ZOOM,MAX_ZOOM,clamp,relation,kind,visible,layout,project,move,fit,curve};
});
