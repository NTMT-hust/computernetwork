const $=s=>document.querySelector(s);let videos=[],current=null,player=null,lastLog=-1;
const playerLogHeader=['t','bitrate_kbps','throughput_kbps','buffer_s','event'];let playerLogRows=[playerLogHeader],experimentStartTime=null,experimentActive=false,experimentSucceeded=false;
function playerSample(event=''){
 const row=[(Date.now()/1000).toFixed(2),'','','',event];
 if(player){
  try{const list=player.getBitrateInfoListFor('video')||[],quality=player.getQualityFor('video'),info=list[quality];if(info&&Number.isFinite(Number(info.bitrate)))row[1]=(Number(info.bitrate)/1000).toFixed(0)}catch{}
  try{const value=Number(player.getAverageThroughput('video'));if(Number.isFinite(value))row[2]=value.toFixed(0)}catch{}
  try{const value=Number(player.getBufferLength('video'));if(Number.isFinite(value))row[3]=value.toFixed(2)}catch{}
 }
 playerLogRows.push(row);
 updateRunActions();
}
function attachPlayerLogger(instance){
 instance.on(dashjs.MediaPlayer.events.BUFFER_EMPTY,()=>{if(player===instance)playerSample('stall')});
 instance.on(dashjs.MediaPlayer.events.QUALITY_CHANGE_RENDERED,e=>{if(player===instance&&e.mediaType==='video')playerSample('switch')});
}
function playerLogCsv(){return playerLogRows.map(row=>row.map(value=>{const text=String(value??'');return /[",\n]/.test(text)?`"${text.replaceAll('"','""')}"`:text}).join(',')).join('\n')+'\n'}
function updateRunActions(){const hasRun=experimentStartTime!==null;$('#downloadPlayerLog').disabled=!hasRun;$('#saveRun').disabled=!hasRun||experimentActive||!experimentSucceeded;}
setInterval(()=>playerSample(),1000);
function addLogs(items){const box=$('#logs');if(lastLog<0)box.innerHTML='';for(const x of items){if(x.id<=lastLog)continue;const el=document.createElement('div');el.className='logline '+x.kind;el.textContent=x.text;box.appendChild(el);lastLog=x.id;}box.scrollTop=box.scrollHeight;}
async function poll(){try{const r=await fetch('/api/logs'),d=await r.json();addLogs(d.logs);$('#runState').textContent=d.running?'● RUNNING':'● IDLE';$('#runState').style.color=d.running?'#55d39b':'';$('#currentCommand').textContent=d.command||'No command running';$('#currentCommand').classList.toggle('active',Boolean(d.command));if(experimentActive&&Date.now()/1000>experimentStartTime+2&&!d.running){playerSample();experimentActive=false;experimentSucceeded=d.last_command_kind==='experiment'&&d.last_exit_code===0;if(experimentSucceeded){$('#runMessage').textContent=`Schedule finished successfully. Captured ${Math.max(0,playerLogRows.length-1)} player samples; save this run when ready.`;}else{$('#runMessage').textContent=`Schedule failed (exit ${d.last_exit_code??'unknown'}). Check the terminal log; this run cannot be saved.`;}updateRunActions();}}catch{}setTimeout(poll,800)}
function stopPlayer(){if(player){player.reset();player=null}const v=$('#player');v.pause();v.removeAttribute('src');v.load()}
function choose(){const key=$('#videos').value;current=videos.find(v=>v.key===key)||null;stopPlayer();const v=$('#player');$('#videoEmpty').style.display=current?'none':'flex';$('#selectedName').textContent=current?.name||'No video selected';$('#sourceInfo').textContent=current?(current.encoded?'DASH package ready · manifest.mpd':'Source video · ready to encode'):'Add a video to get started';$('#encodedBadge').textContent=current?(current.encoded?'DASH READY':'NOT ENCODED'):'NO VIDEO';$('#encodedBadge').className='badge '+(current?.encoded?'ready':'');$('#encode').disabled=!current||current.encoded;$('#encode').textContent=current?.encoded?'Already encoded':'Encode to DASH ↗';if(current){if(current.encoded&&window.dashjs){player=dashjs.MediaPlayer().create();attachPlayerLogger(player);player.initialize(v,current.url,false);player.updateSettings({streaming:{abr:{ABRStrategy:$('#strategy').value}}});}else v.src=current.url;}}
async function loadVideos(){const r=await fetch('/api/videos'),d=await r.json();videos=d.videos;const sel=$('#videos');sel.innerHTML='';if(!videos.length)sel.innerHTML='<option value="">No videos yet — add one</option>';for(const x of videos){const o=document.createElement('option');o.value=x.key;o.textContent=x.name+(x.encoded?' · encoded':' · source');sel.append(o)}if(!d.ffmpeg){$('#sourceInfo').textContent='FFmpeg not detected · install it to encode';}choose()}
$('#videos').addEventListener('change',choose);$('#strategy').addEventListener('change',()=>{if(player)player.updateSettings({streaming:{abr:{ABRStrategy:$('#strategy').value}}})});
$('#encode').onclick=async()=>{if(!current)return;$('#encode').disabled=true;const r=await fetch('/api/encode',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:current.key,filename:current.name})});const d=await r.json();if(d.error)alert(d.error);else{const timer=setInterval(async()=>{await loadVideos();if(videos.some(v=>v.key===current?.key&&v.encoded))clearInterval(timer)},2500)}};
$('#experiment').onclick=async()=>{if(!current?.encoded){$('#runMessage').textContent='Select an encoded DASH video first.';return}if(!player||$('#player').paused){$('#runMessage').textContent='Press Play on the video before starting the experiment.';return}if(player)player.updateSettings({streaming:{abr:{ABRStrategy:$('#strategy').value}}});playerLogRows=[playerLogHeader];experimentStartTime=Date.now()/1000;experimentActive=true;experimentSucceeded=false;playerSample();$('#runMessage').textContent='Experiment running. Keep the video playing until the schedule finishes.';updateRunActions();try{const response=await fetch('/api/experiment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({strategy:$('#strategy').value})}),d=await response.json();if(d.error)throw new Error(d.error);if(!d.started){experimentActive=false;experimentStartTime=null;experimentSucceeded=false;$('#runMessage').textContent='Schedule did not start. Check the terminal log and Linux/tc setup.';updateRunActions();return}if(!$('#runName').value.trim())$('#runName').value=`${$('#strategy').value}_run_${new Date().toISOString().replace(/[:.]/g,'-')}`;}catch(error){experimentActive=false;experimentStartTime=null;experimentSucceeded=false;$('#runMessage').textContent=error.message||'Could not start the experiment.';updateRunActions();}};
$('#player').addEventListener('ended',async()=>{if(!experimentActive)return;$('#runMessage').textContent='Video ended. Stopping the bandwidth schedule…';try{const response=await fetch('/api/experiment/stop',{method:'POST'}),data=await response.json();if(!data.stopped)$('#runMessage').textContent=data.reason||'The schedule is finishing.';}catch{$('#runMessage').textContent='Video ended; waiting for the schedule process to stop.'}});
$('#upload').onchange=async e=>{const f=e.target.files[0];if(!f)return;const data=await new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=no;r.readAsDataURL(f)});const d=await(await fetch('/api/upload',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:f.name,data})})).json();if(d.error)alert(d.error);await loadVideos();$('#videos').value=videos.find(v=>v.name===d.saved)?.key||'';choose();e.target.value=''};
$('#clearLog').onclick=()=>{$('#logs').innerHTML='<div class="empty-log">Log cleared.<br><span>New command output will appear here.</span></div>'};loadVideos();poll();
$('#terminalForm').addEventListener('submit',async e=>{e.preventDefault();const input=$('#terminalInput'),command=input.value.trim();if(!command)return;$('#terminalError').textContent='';try{const r=await fetch('/api/command',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({command})}),d=await r.json();if(d.error)$('#terminalError').textContent=d.error;else input.value=''}catch{$('#terminalError').textContent='Could not reach the local command server.'}});
$('#downloadPlayerLog').addEventListener('click',()=>{const url=URL.createObjectURL(new Blob([playerLogCsv()],{type:'text/csv'})),link=document.createElement('a');link.href=url;link.download='player_log.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
$('#saveRun').addEventListener('click',async()=>{const name=$('#runName').value.trim();if(!name){$('#runMessage').textContent='Enter a result folder name first.';return}const button=$('#saveRun');button.disabled=true;$('#runMessage').textContent='Saving player and bandwidth logs…';try{const response=await fetch('/api/save-run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,player_log:playerLogCsv(),started_at:experimentStartTime})}),data=await response.json();if(data.error)throw new Error(data.error);$('#runMessage').textContent=`Saved dash/results/${data.saved}/. Generating plot…`;await loadResults(data.saved);await generateSelectedPlot();$('#runMessage').textContent=`Saved dash/results/${data.saved}/ with its plot.`;}catch(error){$('#runMessage').textContent=error.message||'Could not save the run.';button.disabled=experimentStartTime===null||experimentActive;}});

let resultRuns=[];
function selectedResult(){return resultRuns.find(run=>run.name===$('#resultRuns').value)||null;}
function renderResult(){
 const run=selectedResult(),stats=$('#resultStats'),plotBox=$('#plotBox'),generate=$('#generatePlot'),message=$('#resultsMessage'),links=$('#resultLinks');
 stats.hidden=!run;plotBox.hidden=!run||!run.plot;links.hidden=!run||(!run.player_log&&!run.bandwidth_log);generate.disabled=!run||!run.can_plot;
 if(!run){message.textContent='No saved runs found. Put player_log.csv and bw_log.csv in dash/results/<run-name>/.';return;}
 message.textContent=run.can_plot?'':'This run needs both CSV log files before a plot can be generated.';
 $('#avgBitrate').textContent=run.average_bitrate_kbps==null?'—':`${run.average_bitrate_kbps} kbps`;
 $('#switchCount').textContent=run.switches;$('#stallCount').textContent=run.stalls;
 $('#minBuffer').textContent=run.minimum_buffer_s==null?'—':`${run.minimum_buffer_s} s`;
 $('#playerCsv').hidden=!run?.player_log;$('#bandwidthCsv').hidden=!run?.bandwidth_log;
 if(run?.player_log)$('#playerCsv').href=run.player_log;
 if(run?.bandwidth_log)$('#bandwidthCsv').href=run.bandwidth_log;
 if(run?.plot){const url=`${run.plot}?v=${Date.now()}`;$('#resultPlot').src=url;$('#openPlot').href=run.plot;$('#downloadPlot').href=run.plot;}
 generate.textContent=run.plot?'Regenerate plot':'Generate plot';
}
async function loadResults(preferred=null){
 try{
  const response=await fetch('/api/results'),data=await response.json();resultRuns=data.runs||[];
  const select=$('#resultRuns'),previous=preferred||select.value;select.innerHTML='';
  for(const run of resultRuns){const option=document.createElement('option');option.value=run.name;option.textContent=`${run.name} · ${run.samples} samples`;select.append(option);}
  if(!resultRuns.length){select.innerHTML='<option value="">No saved runs</option>';}
  else select.value=resultRuns.some(run=>run.name===previous)?previous:resultRuns[0].name;
  renderResult();
 }catch{$('#resultsMessage').textContent='Could not load saved results.';}
}
async function generateSelectedPlot(){
 const run=selectedResult();if(!run||!run.can_plot)return;
 const button=$('#generatePlot'),message=$('#resultsMessage');button.disabled=true;message.textContent='Generating plot…';
 try{
  const response=await fetch('/api/plot',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run:run.name})});
  const data=await response.json();if(data.error)throw new Error(data.error);
  for(let attempt=0;attempt<60;attempt++){
   await new Promise(resolve=>setTimeout(resolve,500));
   const result=await fetch('/api/results'),latest=await result.json();
   const found=(latest.runs||[]).find(item=>item.name===run.name);
   if(found?.plot){resultRuns=latest.runs;$('#resultRuns').value=run.name;renderResult();message.textContent='Plot ready.';return;}
  }
  message.textContent='Plot is still running. Check the terminal log for errors.';
 }catch(error){message.textContent=error.message||'Could not generate the plot.';}
 button.disabled=!selectedResult()?.can_plot;
}
$('#resultRuns').addEventListener('change',renderResult);
$('#refreshResults').addEventListener('click',()=>loadResults($('#resultRuns').value));
$('#generatePlot').addEventListener('click',generateSelectedPlot);
loadResults();
