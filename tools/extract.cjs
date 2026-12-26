// Loest den Spielcode aus dem Originalbundle und bindet ihn an npm three@0.180
const fs=require('fs'),path=require('path'),R=path.join(__dirname,'..');
const acorn=require('acorn');
const s=fs.readFileSync(R+'/orig/fpv.js','utf8');const{T0,GS}=require(R+'/refs.json');
const body=acorn.parse(s,{ecmaVersion:2022}).body[0].expression.callee.body.body;
const end=body[body.length-1].end, ctl=s.slice(body[0].start,T0);let game=s.slice(GS,end);
const map={e5:'PCFShadowMap',Y2:'DoubleSide',i0:'EquirectangularReflectionMapping',Z3:'RepeatWrapping',P2:'SRGBColorSpace',X1:'Vector2',E2:'Quaternion',F:'Vector3',h2:'Matrix4',X2:'Euler',k1:'Color',_3:'MeshBasicMaterial',j2:'Float32BufferAttribute',x4:'BufferGeometry',F2:'Mesh',T2:'PerspectiveCamera',D4:'Group',B0:'FogExp2',z0:'Scene',k0:'CanvasTexture',q0:'ShapeUtils',Z0:'MeshLambertMaterial',$0:'HemisphereLight',j0:'DirectionalLight',d8:'WebGLRenderer'};
const imp='import {'+Object.entries(map).map(([a,b])=>b+' as '+a).join(',')+"} from 'three';\n";
fs.writeFileSync(__dirname+'/src/game.base.js',imp+ctl+'\n'+game);
let n=0;const rep=(a,b)=>{const k=game.split(a).length-1;if(k!==1)throw Error(k+'x '+a);game=game.replace(a,()=>b);n++};
// 4 Einhaengepunkte
rep('l.receiveShadow=t!=="shade"','l.receiveShadow=t!=="shade",HOOK.surface(t,l,e)');
rep('w4.shadowMap.autoUpdate=!1','w4.shadowMap.autoUpdate=!1,HOOK.renderer(w4,g0,qo,s4)');
rep('g0.add(J2.group)','g0.add(J2.group),HOOK.world(i,J2,b5,()=>{E5=!0,_0.x=1e4})');
rep('b5=await F7();','b5=await F7(),await HOOK.load(b5);');
fs.writeFileSync(__dirname+'/src/game.hooked.js',imp+"import * as HOOK from './upgrade.js';\n"+ctl+'\n'+game);
console.log('hooks',n,'ctl',ctl.length,'game',game.length);
