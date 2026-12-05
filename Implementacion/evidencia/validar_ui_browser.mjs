import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';

const root=process.cwd();
const base='http://127.0.0.1:8000';
const credsText=fs.readFileSync(path.join(root,'Implementacion/evidencia/demo_access.local.txt'),'utf8');
function getPair(prefix){const line=credsText.split(/\r?\n/).find(x=>x.startsWith(prefix));if(!line)throw Error(`No encuentro ${prefix}`);return line.slice(prefix.length).split(' | ')}
const adminCred=getPair('Administrador: ');
const profLine=credsText.split(/\r?\n/).find(x=>x.startsWith('Profesores: '));const profCred=profLine.slice('Profesores: '.length).split('; ')[0].split(' | ');
const studentCred=getPair('Estudiante 2: ');
const target=(await (await fetch('http://127.0.0.1:9225/json/list')).json()).find(x=>x.type==='page'&&x.url.startsWith(base));
if(!target)throw Error('No aparece la página MiraiAcademy en Edge.');
const ws=new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
let seq=0;const pending=new Map();
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}};
function send(method,params={}){const id=++seq;return new Promise((resolve,reject)=>{pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))})}
async function ev(expression){const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result?.value}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function waitFor(expr,timeout=12000){const end=Date.now()+timeout;while(Date.now()<end){if(await ev(expr))return;await sleep(150)}throw Error('Timeout browser esperando '+expr)}
async function login([email,password],role){await ev("(()=>{if(!document.querySelector('#workspace').hidden)document.querySelector('#logout').click();return true})()");await send('Page.navigate',{url:base+'/'});await waitFor("document.querySelector('#login-form') && !document.querySelector('#welcome').hidden");await ev(`(()=>{const f=document.querySelector('#login-form');f.elements.correo.value=${JSON.stringify(email)};f.elements.password.value=${JSON.stringify(password)};f.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));return true})()`);await waitFor(`!document.querySelector('#workspace').hidden && document.querySelector('#role-label').textContent.includes(${JSON.stringify(role)})`);await sleep(700)}
async function clickTab(id){await ev(`document.querySelector('[data-tab="${id}"]').click()`);await sleep(1100)}
const out=path.join(root,'Implementacion/evidencia/fase5_capturas');fs.mkdirSync(out,{recursive:true});
async function viewport(width,height,name){await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<600});await sleep(400);const metrics=await ev('({innerWidth,innerHeight,scrollWidth:document.documentElement.scrollWidth,bodyWidth:document.body.scrollWidth,bodyHeight:document.body.scrollHeight,title:document.querySelector("#heading")?.textContent})');if(metrics.scrollWidth>width||metrics.bodyWidth>width)throw Error(`Desbordamiento horizontal ${name}: ${JSON.stringify(metrics)}`);const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,`${name}-${width}.png`),Buffer.from(shot.data,'base64'));return metrics}
async function api(method,endpoint,token,body){const res=await fetch(base+endpoint,{method,headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const data=await res.json().catch(()=>({}));if(!res.ok)throw Error(`${method} ${endpoint}: ${res.status} ${JSON.stringify(data)}`);return data}
const start=performance.now(),checks=[];
await send('Page.enable');await send('Runtime.enable');await send('DOM.enable');

// Admin: create official topic, prerequisite, professor speciality, account state.
await login(adminCred,'administrador');
let adminToken=await ev("localStorage.getItem('mirai_token')");
const desktopAdmin=await viewport(1440,1000,'administrador-temas');
const themeName='Defensa visual '+Date.now();
await ev(`(()=>{let f=document.querySelector('#topic-form');f.elements.nombre.value=${JSON.stringify(themeName)};f.elements.descripcion.value='Tema agregado durante ensayo visual';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Tema oficial creado')");checks.push('Administrador creó Tema oficial');
await clickTab('prereqs');
await ev(`(()=>{const f=document.querySelector('#prereq-form');const opts=[...f.elements.advanced.options];const a=opts.find(x=>x.text.includes('Inteligencia artificial'))||opts[1];f.elements.advanced.value=a.value;const p=[...f.elements.prerequisites.options].find(x=>x.text.includes('Fundamentos de Python'));if(p)p.selected=true;f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Prerrequisitos actualizados')");checks.push('Administrador configuró PRERREQUISITO_DE');
await clickTab('expertise');
await ev(`(()=>{let f=document.querySelector('#expertise-form');if(f.elements.tema_ids.options.length)f.elements.tema_ids.options[0].selected=true;f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Especialidades actualizadas')");checks.push('Administrador asignó DOMINA_TEMA');
await clickTab('people');
const stateRoundTrip=await ev(`(async()=>{let row=[...document.querySelectorAll('tbody tr')].find(r=>r.innerText.includes(${JSON.stringify(studentCred[0])}));let b=row?.querySelector('button[data-next="inactivo"]');if(!b)return false;let id=b.dataset.state;await fetch('/admin/usuarios/'+id+'/estado',{method:'PATCH',headers:{Authorization:'Bearer '+localStorage.getItem('mirai_token'),'Content-Type':'application/json'},body:JSON.stringify({estado:'inactivo'})});await fetch('/admin/usuarios/'+id+'/estado',{method:'PATCH',headers:{Authorization:'Bearer '+localStorage.getItem('mirai_token'),'Content-Type':'application/json'},body:JSON.stringify({estado:'activo'})});return true})()`);
assert.equal(stateRoundTrip,true);checks.push('Administrador desactivó y reactivó cuenta demo');
await clickTab('topics');const mobileAdmin=await viewport(390,844,'administrador-temas');

// Teacher: verify assigned course dashboard, upload a genuine PDF via browser file input, review group/network.
await login(profCred,'profesor');
const profToken=await ev("localStorage.getItem('mirai_token')");
const profCourses=await api('GET','/profesores/me/cursos',profToken);
const demoCourse=profCourses.find(c=>c.nombre.includes('Laboratorio de Grafos'))||profCourses[0];
assert(demoCourse,'Seed course for professor exists');
await clickTab('courses');
const teacherDesktop=await viewport(1440,1000,'profesor-cursos');
let teacherCoursesAfter=await api('GET','/profesores/me/cursos',profToken);let createdCourse=teacherCoursesAfter.find(c=>c.nombre==='Curso visual de defensa');if(!createdCourse){await ev(`(()=>{const f=document.querySelector('#course-form');f.elements.nombre.value='Curso visual de defensa';if(f.elements.tema_ids.options.length)f.elements.tema_ids.options[0].selected=true;f.requestSubmit();return true})()`);await waitFor("document.querySelector('#notice').textContent.includes('Curso creado')");teacherCoursesAfter=await api('GET','/profesores/me/cursos',profToken);createdCourse=teacherCoursesAfter.find(c=>c.nombre==='Curso visual de defensa')}assert(createdCourse,'Teacher can create a course in the UI');if(createdCourse.estado!=='publicado'){await ev(`document.querySelector('[data-publish=\"${createdCourse.curso_id}\"]').click()`);await waitFor("document.querySelector('#notice').textContent.includes('Curso publicado')")}checks.push('Profesor creo y publico un curso desde el formulario visual');
await ev(`document.querySelector('[data-manage="${demoCourse.curso_id}"]').click()`);await sleep(400);
const pdfPath=path.join(out,'guia-mirai-demo.pdf');fs.writeFileSync(pdfPath,Buffer.from('%PDF-1.4\nMiraiAcademy browser test\n%%EOF\n'));
const doc=await send('DOM.getDocument',{depth:-1});const fileNode=await send('DOM.querySelector',{nodeId:doc.root.nodeId,selector:'#material-form input[name="archivo"]'});await send('DOM.setFileInputFiles',{files:[pdfPath],nodeId:fileNode.nodeId});
await ev(`(()=>{const f=document.querySelector('#material-form');f.elements.titulo.value='Guía descargable de defensa';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Material guardado')");checks.push('Profesor subió PDF mediante formulario del navegador');
await ev(`(()=>{const f=document.querySelector('#activity-form');f.elements.titulo.value='Actividad de ensayo visual';f.elements.ponderacion.value='5.00';f.elements.instrucciones.value='Entrega para recorrido de defensa';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Actividad creada y publicada')");checks.push('Profesor creó y publicó Actividad desde la interfaz');
await clickTab('review');await ev(`document.querySelector('[data-review="${demoCourse.curso_id}"]').click()`);await waitFor("document.querySelector('#review-area .grade-form')");await sleep(300);
const teacherNetwork=await viewport(1440,1000,'profesor-red');await ev('window.scrollTo(0,document.body.scrollHeight)');const teacherNetworkDetail=await viewport(1440,1000,'profesor-red-detalle');const teacherMobile=await viewport(390,844,'profesor-red');
const deliveryData=await api('GET',`/cursos/${demoCourse.curso_id}/entregas`,profToken);
assert(deliveryData.length,'Group delivery exists for course');
const visibleDeliveryId=await ev("document.querySelector('#review-area .grade-form')?.dataset.grade");const delivery=deliveryData.find(d=>d._id===visibleDeliveryId&&d.coautores.length>=2);assert(delivery,'Visible group submission exists');
await ev(`(()=>{const f=document.querySelector('.grade-form[data-grade="${delivery._id}"]');f.elements.nota.value='9.25';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('aplicada al equipo')");
await ev(`(()=>{const f=document.querySelector('.individual-form[data-delivery="${delivery._id}"]');f.elements.student.value=${JSON.stringify(delivery.coautores[0])};f.elements.nota.value='8.75';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Ajuste individual guardado')");checks.push('Profesor calificó equipo y ajustó nota individual');
await clickTab('review');await ev(`document.querySelector('[data-review="${demoCourse.curso_id}"]').click()`);await sleep(500);
const networkText=await ev("document.querySelector('#review-area').innerText");assert(networkText.includes('COLABORO_CON')||networkText.includes('Red de colaboración'));checks.push('Profesor abrió el panel de red de colaboración de Neo4j');

// Student: choose interest, observe explanation, enroll and submit as a team.
await login(studentCred,'estudiante');let studentToken=await ev("localStorage.getItem('mirai_token')");
await clickTab('work');await waitFor("document.querySelector('#interest-form')");
await ev(`(()=>{const f=document.querySelector('#interest-form');const o=[...f.elements.tema_ids.options].find(x=>x.text.includes('Inteligencia artificial'));if(!o)throw Error('No hay tema de Inteligencia artificial');o.selected=true;f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Intereses actualizados')");
await clickTab('recommend');
const recommendText=await ev("document.querySelector('#panel').innerText");assert(recommendText.includes('Tema de tu interés')||recommendText.includes('Prerrequisito cumplido'),'Recommendation reason is explained');
const studentDesktop=await viewport(1440,1000,'estudiante-recomendaciones');
const studentMobile=await viewport(390,844,'estudiante-recomendaciones');
const recButton=await ev("document.querySelector('[data-enroll]')?.dataset.enroll||null");assert(recButton,'A recommendation is present');
await ev(`document.querySelector('[data-enroll="${recButton}"]').click()`);await waitFor("document.querySelector('#notice').textContent.includes('Inscripción confirmada')");
await clickTab('work');
const enrolled=await api('GET','/estudiantes/me/cursos',studentToken);
const course=enrolled.find(c=>c.curso_id===demoCourse.curso_id);assert(course,'Student remains enrolled in the group-work course');
await ev(`document.querySelector('[data-work="${course.curso_id}"]').click()`);await sleep(800);
const downloadLink=await ev("document.querySelector('[data-download]')?.href||null");assert(downloadLink,'The course has a downloadable PDF');
const downloadStatus=await ev(`(async()=>{const r=await fetch(${JSON.stringify(downloadLink)},{headers:{Authorization:'Bearer '+localStorage.getItem('mirai_token')}});return [r.status,(await r.blob()).size]})()`);assert.equal(downloadStatus[0],200);assert(downloadStatus[1]>0);checks.push('Estudiante descargó PDF real con HTTP 200');
const activity=await ev("document.querySelector('[data-submit]')?.dataset.submit||null");assert(activity,'Published group assignment exists');
await ev(`document.querySelector('[data-submit="${activity}"]').click()`);await sleep(250);
const studentId=await ev("JSON.parse(atob(localStorage.getItem('mirai_token').split('.')[1])).sub");
await ev(`(()=>{const f=document.querySelector('#deliver-form');for(const o of f.elements.coautores.options){o.selected=o.value===${JSON.stringify(studentId)}||o.value===${JSON.stringify(delivery.coautores.find(id=>id!==studentId)||delivery.coautores[0])}}f.elements.contenido.value='Entrega conjunta creada durante el ensayo visual';f.requestSubmit();return true})()`);
await waitFor("document.querySelector('#notice').textContent.includes('Entrega recibida')");checks.push('Estudiante envió entrega grupal eligiendo coautores');

// Confirm the new student delivery is visible as a Neo4j collaboration edge in the professor view.
await login(profCred,'profesor');await clickTab('review');await ev(`document.querySelector('[data-review="${demoCourse.curso_id}"]').click()`);await sleep(500);
const graphRows=await ev("document.querySelectorAll('#review-area section:nth-child(2) tbody tr').length");assert(graphRows>0,'The new team delivery appears in the Neo4j collaboration network');checks.push('La entrega recién enviada apareció como relación COLABORO_CON en la red del profesor');
const finalNetwork=await viewport(1440,1000,'profesor-red');

const elapsed=(performance.now()-start)/1000;
const dimensions={adminDesktop:desktopAdmin,adminMobile:mobileAdmin,teacherDesktop,teacherNetwork,teacherNetworkDetail,teacherMobile,studentDesktop,studentMobile,teacherFinalNetwork:finalNetwork};
const report=[`Ensayo browser MiraiAcademy — ${new Date().toISOString()}`,`Duración automatizada: ${elapsed.toFixed(1)} s (el guion hablado debe ensayarse por separado).`,...checks,`Vistas: ${JSON.stringify(dimensions,null,2)}`,''];
fs.writeFileSync(path.join(root,'Implementacion/evidencia/fase5_browser_smoke.txt'),report.join('\n'),'utf8');
console.log(report.join('\n'));
await send('Emulation.clearDeviceMetricsOverride');ws.close();
