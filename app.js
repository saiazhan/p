/* Учебная логика интерфейса. Сетевых соединений и удалённого доступа к файлам нет. */
(function () {
"use strict";
var devices = SAMPLE_DEVICES.map(function(d,i){return Object.assign({id:"sample-"+i,favorite:false},d);});
var selectedId = null, currentDeviceId = null, localFiles = [];
function $(id){return document.getElementById(id);}
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function getDevice(id){for(var i=0;i<devices.length;i++)if(String(devices[i].id)===String(id))return devices[i];return null;}
function showView(name){
 var views=document.querySelectorAll(".view"), nav=document.querySelectorAll(".nav");
 for(var i=0;i<views.length;i++)views[i].classList.toggle("active",views[i].id===name);
 for(i=0;i<nav.length;i++)nav[i].classList.toggle("active",nav[i].getAttribute("data-view")===name);
 var labels={devices:"Устройства",files:"Файловая система",terminal:"Консоль",settings:"Настройки стенда",connection:"Устройство"};
 $("breadcrumb").textContent=labels[name]||name;
}
function deviceRow(d, favoriteCopy){
 var move=d.type==="fixed"?"dynamic":"fixed", moveText=d.type==="fixed"?"В нефиксированные":"В фиксированные";
 return '<article class="device-row"><div class="device-symbol">▣</div><div class="device-main"><b>'+esc(d.name)+'</b><span>'+esc(d.ip)+' : '+esc(d.port)+'</span><small>'+esc(d.description||"Без описания")+'</small></div><div class="device-actions"><button class="star '+(d.favorite?"selected":"")+'" title="Избранное" data-star="'+esc(d.id)+'">'+(d.favorite?"★":"☆")+'</button><button class="button small" data-connect="'+esc(d.id)+'">Подключиться</button>'+(!favoriteCopy?'<button class="button small" data-move="'+esc(d.id)+'">'+moveText+'</button>':"")+'</div></article>';
}
function renderDevices(){
 var favorites=devices.filter(function(d){return d.favorite;});
 var fixed=devices.filter(function(d){return d.type==="fixed";});
 var dynamic=devices.filter(function(d){return d.type==="dynamic";});
 $("favoriteDevices").innerHTML=favorites.map(function(d){return deviceRow(d,true);}).join("")||'<p class="empty">Добавляй устройства в избранное звёздочкой.</p>';
 $("fixedDevices").innerHTML=fixed.map(function(d){return deviceRow(d,false);}).join("")||'<p class="empty">Список пуст.</p>';
 $("dynamicDevices").innerHTML=dynamic.map(function(d){return deviceRow(d,false);}).join("")||'<p class="empty">Список пуст.</p>';
 $("totalCount").textContent=devices.length;$("fixedCount").textContent=fixed.length;$("dynamicCount").textContent=dynamic.length;$("favoriteCount").textContent=favorites.length;
 renderSettingsList();
}
function renderSettingsList(){
 $("settingsDeviceList").innerHTML=devices.map(function(d){return '<button type="button" class="settings-device '+(String(selectedId)===String(d.id)?"selected":"")+'" data-select="'+esc(d.id)+'"><b>'+esc(d.name)+'</b><span>'+esc(d.ip)+' : '+esc(d.port)+'</span></button>';}).join("")||'<p class="empty">Записей пока нет.</p>';
}
function resetForm(){selectedId=null;$("editId").value="";$("editHeading").textContent="Добавить запись";$("deviceForm").reset();$("devicePort").value="22";renderSettingsList();}
function selectForEdit(id){
 var d=getDevice(id);if(!d)return;selectedId=d.id;$("editId").value=d.id;$("editHeading").textContent="Изменить запись";
 $("deviceName").value=d.name;$("deviceIp").value=d.ip;$("devicePort").value=d.port;$("deviceType").value=d.type;renderSettingsList();
}
function connect(id){
 var d=getDevice(id);if(!d)return;currentDeviceId=d.id;
 $("connectionTitle").textContent=d.name;$("connectionName").textContent=d.name;$("connectionAddress").textContent=d.ip+" : "+d.port;
 $("connectionStatus").textContent="Подключение не выполнено";$("connectionReason").textContent="Сетевой режим отключён в учебном макете. IP и порт отображаются как данные записи; проверка доступности не производится.";
 showView("connection");
}
document.addEventListener("click",function(e){
 var t=e.target.closest("button");if(!t)return;
 if(t.hasAttribute("data-view"))showView(t.getAttribute("data-view"));
 if(t.hasAttribute("data-open"))showView(t.getAttribute("data-open"));
 if(t.hasAttribute("data-connect"))connect(t.getAttribute("data-connect"));
 if(t.hasAttribute("data-star")){var d=getDevice(t.getAttribute("data-star"));if(d){d.favorite=!d.favorite;renderDevices();}}
 if(t.hasAttribute("data-move")){var m=getDevice(t.getAttribute("data-move"));if(m){m.type=m.type==="fixed"?"dynamic":"fixed";renderDevices();}}
 if(t.hasAttribute("data-select"))selectForEdit(t.getAttribute("data-select"));
});
$("deviceForm").addEventListener("submit",function(e){
 e.preventDefault();var id=$("editId").value,d=id?getDevice(id):null;
 var data={name:$("deviceName").value.trim(),ip:$("deviceIp").value.trim(),port:Number($("devicePort").value),type:$("deviceType").value};
 if(!data.name||!data.ip||!data.port||data.port>65535){alert("Проверь название, IP и порт.");return;}
 if(d){d.name=data.name;d.ip=data.ip;d.port=data.port;d.type=data.type;}
 else{data.id="local-"+Date.now();data.favorite=false;data.description="Добавлено локально";data.status="unknown";devices.push(data);}
 resetForm();renderDevices();alert("Запись сохранена в текущем браузере.");
});
$("newDevice").addEventListener("click",resetForm);
$("openDeviceFiles").addEventListener("click",function(){var d=getDevice(currentDeviceId);$("fileDeviceName").textContent=d?d.name:"Не выбрано";$("fileDeviceAddress").textContent=d?d.ip+" : "+d.port:"—";showView("files");});
function addFiles(list){for(var i=0;i<list.length;i++)localFiles.push(list[i]);renderFiles();}
function renderFiles(){
 $("fileRows").innerHTML=localFiles.length?localFiles.map(function(f,i){return '<tr><td>📄 '+esc(f.name)+'</td><td>'+formatSize(f.size)+'</td><td><button class="button small" data-download="'+i+'">Скачать</button></td></tr>';}).join(""):'<tr><td colspan="3" class="empty">Пока нет добавленных файлов.</td></tr>';
}
function formatSize(n){if(n<1024)return n+" Б";if(n<1048576)return (n/1024).toFixed(1)+" КБ";return (n/1048576).toFixed(1)+" МБ";}
$("fileInput").addEventListener("change",function(){addFiles(this.files);this.value="";});
var dz=$("dropZone");["dragenter","dragover"].forEach(function(ev){dz.addEventListener(ev,function(e){e.preventDefault();dz.classList.add("dragover");});});
["dragleave","drop"].forEach(function(ev){dz.addEventListener(ev,function(e){e.preventDefault();dz.classList.remove("dragover");});});
dz.addEventListener("drop",function(e){addFiles(e.dataTransfer.files);});
$("clearFiles").addEventListener("click",function(){localFiles=[];renderFiles();});
document.addEventListener("click",function(e){var b=e.target.closest("[data-download]");if(!b)return;var f=localFiles[Number(b.getAttribute("data-download"))];if(!f)return;var url=URL.createObjectURL(f),a=document.createElement("a");a.href=url;a.download=f.name;document.body.appendChild(a);a.click();document.body.removeChild(a);setTimeout(function(){URL.revokeObjectURL(url);},1000);});
$("terminalForm").addEventListener("submit",function(e){e.preventDefault();var input=$("terminalInput"),v=input.value.trim();if(!v)return;var p=document.createElement("p");p.textContent="demo@local:~$ "+v+"  [текст не выполнен]";$("terminalOutput").appendChild(p);input.value="";});
$("today").textContent=new Date().toLocaleDateString("ru-RU");renderDevices();renderFiles();
}());