"""轻量网页控制台（零前端构建链）：登录页 / 操作台 / 管理后台。

页面为内嵌 HTML + 原生 fetch 调用后端 API，随 FastAPI 同进程提供。
使用占位符替换而非 f-string，避免与 JS 模板字符串的 {} 冲突。
"""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["网页控制台"])

_LAYOUT = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ · GEO/AEO 平台</title>
<style>
*{box-sizing:border-box}
body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;background:#0f1220;color:#e6e8f0;margin:0}
header{background:#161b30;padding:14px 22px;display:flex;align-items:center;gap:16px;border-bottom:1px solid #232a45}
header b{font-size:16px}
header a{color:#9aa3c0;text-decoration:none;margin-left:auto;font-size:13px}
.wrap{max-width:960px;margin:24px auto;padding:0 18px}
.card{background:#1a1f35;padding:22px;border-radius:12px;margin-bottom:16px}
h2{margin:0 0 12px;font-size:18px}
input,select,button,textarea{font:inherit;padding:10px 12px;border-radius:8px;border:1px solid #2c3354;background:#0f1426;color:#e6e8f0;width:100%}
button{background:#4f7cff;color:#fff;border:none;cursor:pointer;font-weight:600;width:auto}
button.alt{background:#2a3150}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}
.mod{background:#11162a;padding:16px;border-radius:10px;border:1px solid #232a45}
.mod h3{margin:0 0 8px;font-size:15px;color:#7fa0ff}
pre{background:#0c1020;padding:12px;border-radius:8px;overflow:auto;max-height:260px;font-size:12px}
 .msg{color:#ffb454;margin-top:8px;font-size:13px}
 .ok{color:#5fd38a}
 .chart{width:100%;height:340px;background:#0c1020;border-radius:10px;margin-top:10px}
 </style>
 <script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
 </head><body>
<header><b>维智 GEO/AEO 智能体 SAAS 平台</b><a href="/docs">API 文档</a></header>
<div class="wrap">__BODY__</div>
<script>
const T=()=>localStorage.getItem('geo_token')||'';
async function api(path,opt={}){
  opt.headers=opt.headers||{};
  if(T())opt.headers['Authorization']='Bearer '+T();
  const r=await fetch(path,opt);
  let j=null;try{j=await r.json()}catch(e){}
  return {r,j};
}
</script></body></html>"""


def _layout(title: str, body: str) -> str:
    return _LAYOUT.replace("__TITLE__", title).replace("__BODY__", body)


@router.get("/login", response_class=HTMLResponse, summary="登录页")
def login_page():
    body = """
    <div class="card">
      <h2>登录</h2>
      <div class="row">
        <input id="u" placeholder="用户名" value="Admin">
        <input id="p" type="password" placeholder="密码" value="123456789">
      </div>
      <div class="row" style="margin-top:12px">
        <button onclick="doLogin()">登录</button>
        <span id="m" class="msg"></span>
      </div>
      <div id="cp" style="display:none;margin-top:14px">
        <h2>首次登录 · 修改密码</h2>
        <div class="row">
          <input id="np" type="password" placeholder="新密码">
          <button class="alt" onclick="doChange()">提交修改</button>
        </div>
        <div id="m2" class="msg"></div>
      </div>
    </div>"""
    script = """
    <script>
    async function doLogin(){
      const m=document.getElementById('m'); m.textContent='';
      const r=await api('/api/v1/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u.value,password:p.value,role:''})});
      if(r.r.status===200 && r.j.token){localStorage.setItem('geo_token',r.j.token);location='/console';}
      else if(r.j && r.j.must_change_password){document.getElementById('cp').style.display='block';m.textContent='请修改初始密码';}
      else m.textContent='登录失败：'+(r.j?JSON.stringify(r.j):r.r.status);
    }
    async function doChange(){
      const m=document.getElementById('m2'); m.textContent='';
      const r=await api('/api/v1/auth/change-password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:u.value,old_password:p.value,new_password:np.value})});
      if(r.r.status===200){m.className='msg ok';m.textContent='修改成功，请重新登录';document.getElementById('cp').style.display='none';}
      else m.textContent='修改失败：'+(r.j?JSON.stringify(r.j):r.r.status);
    }
    </script>"""
    return HTMLResponse(_layout("登录", body + script + """
    <script>
    // P9-A3：按访问域名应用 OEM 贴牌，隐藏平台底层品牌
    (async function(){
      try{
        const r=await fetch('/api/v1/branding/by-host');const j=await r.json();const b=j.branding||{};
        if(b.brand_name)document.title=b.brand_name+' · 登录';
        const h=document.querySelector('header b');if(h&&b.brand_name)h.textContent=b.brand_name;
        if(b.logo){const i=document.createElement('img');i.src=b.logo;i.style.height='22px';i.style.marginRight='8px';if(h)h.parentNode.insertBefore(i,h);}
      }catch(e){}
    })();
    </script>"""))


@router.get("/console", response_class=HTMLResponse, summary="操作控制台（6 大模块指令工作台）")
def console_page():
    body = """
    <div class="card"><h2>指令工作台</h2>
      <div id="mods" class="grid">加载中…</div>
      <h2 style="margin-top:18px">我的任务</h2>
      <div id="tasks"></div>
    </div>"""
    script = """
    <script>
    const tasks=[];
    function dispName(m){return m.display_name||m.key;}
    function renderTasks(){const e=document.getElementById('tasks');e.innerHTML=tasks.length?tasks.map(t=>'<div class="mod"><b>#'+t.id+'</b> '+t.module+' / '+t.action+' <span class="'+(t.status==='done'?'ok':'')+'">'+t.status+'</span><pre>'+(t.result?JSON.stringify(t.result,null,1).slice(0,600):'')+'</pre></div>').join(''):'暂无任务';}
    async function load(){
      try {
        const r=await api('/api/v1/admin/console');
        if(!r.r.ok){document.getElementById('mods').innerHTML='加载失败（请先登录）';return;}
        const mods=(r.j&&r.j.modules)||[];
        document.getElementById('mods').innerHTML=mods.length?mods.map(m=>{
          const acts=(m.actions&&m.actions.length)?m.actions.map(a=>'<option value="'+a+'">'+a+'</option>').join(''):'<option value="">默认动作</option>';
          return '<div class="mod"><h3>'+dispName(m)+' <small style="color:#9aa3c0">'+m.key+'</small></h3><div class="row"><select id="act_'+m.key+'">'+acts+'</select></div><div class="row"><button class="runbtn" data-key="'+m.key+'">下发并执行</button></div></div>';
        }).join(''):'无可用模块';
        document.querySelectorAll('.runbtn').forEach(b=>b.addEventListener('click',()=>run(b.dataset.key)));
      } catch(e){
        document.getElementById('mods').innerHTML='加载异常：'+(e&&e.message?e.message:e);
      }
    }
    async function run(module){
      const action=document.getElementById('act_'+module).value;
      const s=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:module,action:action,payload:{}})});
      if(!s.r.ok){alert('提交失败：'+JSON.stringify(s.j));return;}
      const id=s.j.task_id;
      const p=await api('/api/v1/instructions/'+id+'/process',{method:'POST'});
      tasks.unshift({id:id,module:module,action:action,status:p.r.ok?'done':'failed',result:p.j&&p.j.result});
      renderTasks();
    }
    load();
    </script>"""
    return HTMLResponse(_layout("操作控制台", body + script))


@router.get("/admin", response_class=HTMLResponse, summary="管理后台（用户/模型/审计）")
def admin_page():
    body = """
    <div class="card"><h2>用户管理</h2>
      <div class="row">
        <input id="nu" placeholder="新用户名">
        <input id="npw" placeholder="密码">
        <select id="nrole"><option value="merchant">商家</option><option value="agent">代理商</option><option value="platform_op">运营</option><option value="super_admin">超管</option></select>
        <button onclick="addUser()">创建用户</button>
      </div>
      <div id="umsg" class="msg"></div>
      <div id="users" style="margin-top:12px"></div>
    </div>
    <div class="card"><h2>模型绑定（大/小模型 · API/MCP）</h2><div id="profiles"></div></div>
    <div class="card"><h2>模型用量（成本/配额）</h2><div id="usage"></div></div>
    <div class="card"><h2>指令审计</h2><div id="audit"></div></div>"""
    script = """
    <script>
    async function addUser(){const r=await api('/api/v1/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:nu.value,password:npw.value,role:nrole.value})});document.getElementById('umsg').textContent=r.r.ok?'已创建':'失败：'+(r.j?JSON.stringify(r.j):r.r.status);loadUsers();}
    async function loadUsers(){const r=await api('/api/v1/users');if(r.r.ok)document.getElementById('users').innerHTML=r.j.map(u=>'<div class="mod">'+u.username+' · '+u.role+' · '+(u.is_active?'启用':'禁用')+'</div>').join('');}
    async function loadProfiles(){const r=await api('/api/v1/model-profiles');if(r.r.ok)document.getElementById('profiles').innerHTML=r.j.length?r.j.map(p=>'<div class="mod">'+(p.name||p.module)+' · '+p.provider+'/'+p.model+' · '+p.tier+' · '+p.deploy_mode+(p.is_default?'[默认]':'')+'</div>').join(''):'尚未配置模型画像（默认走全局 Provider）';}
    async function loadUsage(){const r=await api('/api/v1/model-profiles/stats');if(r.r.ok)document.getElementById('usage').innerHTML=r.j.length?r.j.map(u=>'<div class="mod">'+u.provider+' · 调用 '+u.calls+' 次 · token '+u.tokens+'</div>').join(''):'暂无调用记录';}
    async function loadAudit(){const r=await api('/api/v1/admin/audit?limit=30');if(r.r.ok)document.getElementById('audit').innerHTML=r.j.map(a=>'<div class="mod">['+a.ts+'] '+a.action+' '+(a.detail?a.detail.slice(0,80):'')+'</div>').join('');}
    loadUsers();loadProfiles();loadUsage();loadAudit();
    </script>"""
    return HTMLResponse(_layout("管理后台", body + script))


@router.get("/agents", response_class=HTMLResponse, summary="Agent 智能管理中心（每 Agent 模型/自动开关/指令）")
def agents_center_page():
    body = """
    <div class="card"><h2>Agent 智能管理中心</h2>
      <p>每个主功能模块 = 一个专属子 Agent，可独立选择<b>大模型/小模型</b>与 <b>API / MCP</b> 部署，并开关自动运行。</p>
      <div id="agents" class="grid"></div>
    </div>
    <div class="card"><h2>双模型协同绑定（P9-E：大模型推理 · 小模型清洗/分类/校验）</h2>
      <p>每个 Agent 可分别绑定<b>大模型</b>（推理/生成）与<b>小模型</b>（分类/清洗/校验/向量化）。真实缺失自动回落 Mock，零依赖可跑。</p>
      <div class="row">
        <select id="db_module"></select>
        <select id="db_large"><option value="">— 大模型(reasoning) —</option></select>
        <select id="db_small"><option value="">— 小模型(small) —</option></select>
        <button onclick="dualBind()">一键绑定双模型</button>
        <button class="alt" onclick="testDual()">测试连通</button>
        <span id="dbmsg" class="msg"></span>
      </div>
    </div>
    <div class="card"><h2>模型画像配置（绑定到 Agent）</h2>
      <div class="row">
        <select id="pf_id"><option value="">— 新建 —</option></select>
        <select id="pf_module"></select>
        <select id="pf_role"><option value="reasoning">推理 reasoning</option><option value="embedding">向量化 embedding</option><option value="classification">分类 classification</option><option value="cleaning">清洗 cleaning</option><option value="validation">校验 validation</option></select>
        <input id="pf_name" placeholder="名称">
        <input id="pf_provider" placeholder="provider(mock/deepseek/...)" value="mock">
        <input id="pf_model" placeholder="model">
      </div>
      <div class="row">
        <select id="pf_tier"><option value="large">大模型</option><option value="small">小模型</option></select>
        <select id="pf_mode"><option value="api">API</option><option value="mcp">MCP</option></select>
        <select id="pf_status"><option value="active">启用</option><option value="disabled">停用</option></select>
        <input id="pf_url" placeholder="base_url" style="flex:2">
      </div>
      <div class="row">
        <input id="pf_edge" placeholder="edge(边缘地址:仅小模型)" style="flex:1.5">
        <input id="pf_quant" placeholder="quantization(量化:q4/int8)" style="flex:1.5">
        <input id="pf_key" placeholder="api_key(留空用全局)" style="flex:2">
      </div>
      <div class="row">
        <label><input type="checkbox" id="pf_autorun" checked> 自动运行</label>
        <label><input type="checkbox" id="pf_default"> 默认</label>
        <button onclick="savePf()">保存画像</button>
        <button class="alt" onclick="delPf()" id="dbtn" style="display:none">删除</button>
      </div>
      <div id="pfmsg" class="msg"></div>
      <div id="profiles" class="grid" style="margin-top:12px"></div>
    </div>"""
    script = """
    <script>
    let AGENTS=[], PROFILES=[];
    async function load(){
      const c=await api('/api/v1/agents/center'); AGENTS=(c.j&&c.j.agents)||[];
      document.getElementById('agents').innerHTML=AGENTS.length?AGENTS.map(a=>{
        const m=a.model; const mb=m?(''+m.provider+'/'+(m.model||'?')+' · '+m.tier+' · '+m.deploy_mode+(m.auto_run?' · 自动':'')):'未绑定(走全局)';
        const acts=(a.actions||[]).slice(0,6).join(', ');
        return '<div class=\"mod\"><h3>'+(a.display_name||a.key)+' <small style=\"color:#9aa3c0\">'+a.key+'</small></h3><div>模型: '+mb+'</div><div style=\"color:#9aa3c0;font-size:12px\">动作: '+(acts||'-')+'</div><div class=\"row\" style=\"margin-top:8px\"><button onclick=\"runAgent(\\''+a.key+'\\')\">下发指令</button></div></div>';
      }).join(''):'无 Agent';
      const ps=await api('/api/v1/model-profiles'); PROFILES=ps.j||[];
      const mods=AGENTS.map(a=>'<option value=\"'+a.key+'\">'+(a.display_name||a.key)+'</option>').join('');
      document.getElementById('pf_module').innerHTML=mods;
      document.getElementById('db_module').innerHTML=mods;
      const largeOpts='<option value=\"\">— 大模型(reasoning) —</option>'+PROFILES.filter(p=>p.tier!=='small').map(p=>'<option value=\"'+p.id+'\">'+(p.name||p.module)+' · '+p.provider+'/'+(p.model||'?')+'</option>').join('');
      const smallOpts='<option value=\"\">— 小模型(small) —</option>'+PROFILES.filter(p=>p.tier==='small').map(p=>'<option value=\"'+p.id+'\">'+(p.name||p.module)+' · '+p.provider+'/'+(p.model||'?')+'</option>').join('');
      document.getElementById('db_large').innerHTML=largeOpts;
      document.getElementById('db_small').innerHTML=smallOpts;
      document.getElementById('profiles').innerHTML=PROFILES.map(p=>'<div class=\"mod\"><b>'+(p.name||p.module)+'</b> ['+(p.role||'reasoning')+'] '+p.provider+'/'+(p.model||'?')+' · '+p.tier+' · '+p.deploy_mode+(p.status==='disabled'?' 停用':'')+(p.auto_run?' · 自动':'')+(p.is_default?' [默认]':'')+'<br><button class=\"alt\" onclick=\"editPf('+p.id+')">编辑</button> <button class=\"alt\" onclick=\"testPf('+p.id+')\">测试</button></div>').join('')||'尚未配置';
      const sel=document.getElementById('pf_id'); sel.innerHTML='<option value=\"\">— 新建 —</option>'+PROFILES.map(p=>'<option value=\"'+p.id+'\">'+(p.name||p.module)+'</option>').join('');
    }
    async function dualBind(){
      const module=document.getElementById('db_module').value;
      if(!module){document.getElementById('dbmsg').textContent='请选择 Agent';return;}
      const large=document.getElementById('db_large').value;
      const small=document.getElementById('db_small').value;
      let ok=true;
      if(large){const r=await api('/api/v1/model-profiles/bind',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:module,role:'reasoning',copy_from:Number(large)})}); if(!r.r.ok)ok=false;}
      if(small){for(const role of ['classification','cleaning','validation','embedding']){const r=await api('/api/v1/model-profiles/bind',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:module,role:role,copy_from:Number(small)})}); if(!r.r.ok)ok=false;}}
      document.getElementById('dbmsg').textContent=ok?'双模型已绑定(大模型→reasoning；小模型→分类/清洗/校验/向量化)':'绑定部分失败';
      load();
    }
    async function testDual(){
      const module=document.getElementById('db_module').value; if(!module){document.getElementById('dbmsg').textContent='请选择 Agent';return;}
      const r=await api('/api/v1/model-profiles/module/'+module+'/llm'); 
      document.getElementById('dbmsg').textContent='生效 LLM: '+((r.j&&r.j.llm_type)||'?');
    }
    async function savePf(){
      const id=document.getElementById('pf_id').value;
      const body={name:pf_name.value,module:pf_module.value,role:pf_role.value,provider:pf_provider.value,model:pf_model.value,tier:pf_tier.value,status:pf_status.value,deploy_mode:pf_mode.value,edge:pf_edge.value,quantization:pf_quant.value,base_url:pf_url.value,api_key:pf_key.value,auto_run:pf_autorun.checked,is_default:pf_default.checked};
      let r;
      if(id){r=await api('/api/v1/model-profiles/'+id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
      else{r=await api('/api/v1/model-profiles',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
      document.getElementById('pfmsg').textContent=r.r.ok?'已保存':'失败：'+(r.j?JSON.stringify(r.j):r.r.status);
      load();
    }
    async function editPf(id){
      const r=await api('/api/v1/model-profiles/'+id); if(!r.r.ok)return; const p=r.j;
      document.getElementById('pf_id').value=id; document.getElementById('dbtn').style.display='inline-block';
      pf_name.value=p.name||''; pf_module.value=p.module; pf_role.value=p.role||'reasoning'; pf_provider.value=p.provider; pf_model.value=p.model||'';
      pf_tier.value=p.tier; pf_mode.value=p.deploy_mode; pf_status.value=p.status||'active'; pf_url.value=p.base_url||''; pf_edge.value=p.edge||''; pf_quant.value=p.quantization||''; pf_key.value=''; pf_autorun.checked=!!p.auto_run; pf_default.checked=!!p.is_default;
    }
    async function testPf(id){
      const r=await api('/api/v1/model-profiles/'+id+'/test',{method:'POST'});
      document.getElementById('pfmsg').textContent='测试: '+JSON.stringify(r.j);
    }
    async function delPf(){
      const id=document.getElementById('pf_id').value; if(!id){return;}
      const r=await api('/api/v1/model-profiles/'+id,{method:'DELETE'});
      document.getElementById('pfmsg').textContent=r.r.ok?'已删除':'失败'; document.getElementById('dbtn').style.display='none'; load();
    }
    async function runAgent(module){
      const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:module,action:'',payload:{}})});
      if(!r.r.ok){alert('提交失败：'+JSON.stringify(r.j));return;}
      const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});
      alert(module+' 指令完成: '+p.r.status);
    }
    load();
    </script>"""
    return HTMLResponse(_layout("Agent 管理中心", body + script))


@router.get("/admin/branding", response_class=HTMLResponse, summary="OEM 贴牌配置（P9-A3：logo/品牌名/域名/合同模板）")
def branding_admin_page():
    body = """
    <div class="card"><h2>OEM 贴牌配置</h2>
      <p>为租户（城市代理商）设置独立 Logo / 品牌名 / 二级域名 / 合同模板，实现「隐藏平台底层品牌」。</p>
      <div id="cur" class="msg"></div>
      <div class="row"><input id="tid" placeholder="租户ID" value="1"><input id="brand" placeholder="品牌名称"><input id="logo" placeholder="Logo 地址"></div>
      <div class="row"><input id="domain" placeholder="自定义域名(如 agent-a)" style="flex:2"><input id="ctpl" placeholder="合同模板" style="flex:2"></div>
      <div class="row"><button onclick="save()">保存贴牌</button><span id="m" class="msg"></span></div>
    </div>"""
    script = """
    <script>
    async function load(){
      const r=await api('/api/v1/branding/by-host');
      const b=(r.j&&r.j.branding)||{};
      document.getElementById('cur').textContent='当前访问域名贴牌：'+(b.brand_name||'(默认 维智)')+' '+(b.logo?('['+b.logo+']'):'');
    }
    async function save(){
      const r=await api('/api/v1/branding/set',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenant_id:Number(tid.value),brand_name:brand.value,logo:logo.value,domain:domain.value,contract_template:ctpl.value})});
      document.getElementById('m').textContent=r.r.ok?'已保存':'失败：'+(r.j?JSON.stringify(r.j):r.r.status);
      load();
    }
    load();
    </script>"""
    return HTMLResponse(_layout("OEM 贴牌", body + script))


@router.get("/knowledge", response_class=HTMLResponse, summary="品牌知识图谱（实体/关系/FAQ/一致性）")
def knowledge_page():
    body = """
    <div class="card"><h2>品牌知识图谱</h2>
      <div class="row"><button onclick="build()">构建知识图谱</button><span id="m" class="msg"></span></div>
      <div id="faq" class="grid" style="margin-top:14px"></div>
      <h2 style="margin-top:18px">实体关系图</h2>
      <div id="graph"></div>
      <h2 style="margin-top:18px">一致性校验</h2>
      <div id="cons"></div>
    </div>"""
    script = """
    <script>
    async function build(){
      const r=await api('/api/v1/knowledge/graph');
      if(!r.r.ok){document.getElementById('m').textContent='构建失败';return;}
      const d=r.j;
      document.getElementById('faq').innerHTML=(d.faq_pairs||[]).map(f=>'<div class="mod"><b>'+f.q+'</b><p>'+(f.a||'')+'</p></div>').join('')||'暂无 FAQ';
      document.getElementById('cons').innerHTML=(d.inconsistencies&&d.inconsistencies.length)?d.inconsistencies.map(i=>'<div class="mod">'+JSON.stringify(i)+'</div>').join(''):'<div class="mod ok">未检测到一致性冲突</div>';
      drawGraph(d.entities||[], d.relations||[]);
    }
    function drawGraph(entities, relations){
      const W=920,H=420; const n=entities.length; if(!n){document.getElementById('graph').innerHTML='（无实体）';return;}
      const pos=entities.map((e,i)=>({x:60+(W-120)*(i%5)/4, y:60+Math.floor(i/5)*90, label:e.entity.slice(0,8)}));
      let edges='';
      relations.slice(0,40).forEach(r=>{const a=entities.findIndex(e=>e.entity===r.subject),b=entities.findIndex(e=>e.object===r.object);if(a>=0&&b>=0){edges+='<line x1="'+pos[a].x+'" y1="'+pos[a].y+'" x2="'+pos[b].x+'" y2="'+pos[b].y+'" stroke="#2c3354"/>';}});
      let nodes=pos.map(p=>'<circle cx="'+p.x+'" cy="'+p.y+'" r="22" fill="#1a1f35" stroke="#4f7cff"/><text x="'+p.x+'" y="'+p.y+'" fill="#cdd6f4" font-size="10" text-anchor="middle">'+p.label+'</text>').join('');
      document.getElementById('graph').innerHTML='<svg width="'+W+'" height="'+H+'" style="background:#0c1020;border-radius:10px">'+edges+nodes+'</svg>';
    }
    build();
    </script>"""
    return HTMLResponse(_layout("品牌知识图谱", body + script))


@router.get("/dashboard", response_class=HTMLResponse, summary="可视化大屏（运营指标 + 渠道分布，ECharts）")
def dashboard_page():
    body = """
    <div class="card"><h2>运营数据大屏</h2>
      <div id="kpis" class="grid"></div>
      <h2 style="margin-top:18px">核心指标</h2>
      <div id="bars" class="chart"></div>
      <h2 style="margin-top:18px">渠道分布</h2>
      <div id="channels" class="chart"></div>
    </div>"""
    script = """
    <script>
    async function load(){
      const r=await api('/api/v1/analytics/dashboard?merchant_id=1');
      if(!r.r.ok){document.getElementById('kpis').innerHTML='加载失败';return;}
      const d=r.j.summary||{};
      const keys=['exposure','clicks','consult','avg_rank'];
      document.getElementById('kpis').innerHTML=keys.map(k=>'<div class="mod"><b>'+k+'</b><br>'+(d[k]??'-')+'</div>').join('');
      const vals=keys.map(k=>Number(d[k])||0);
      echarts.init(document.getElementById('bars')).setOption({
        tooltip:{},grid:{left:60,right:20,top:20,bottom:30},
        xAxis:{type:'category',data:keys,axisLabel:{color:'#9aa3c0'}},
        yAxis:{type:'value',axisLabel:{color:'#9aa3c0'}},
        series:[{type:'bar',data:vals,itemStyle:{color:'#4f7cff'}}]
      });
      const cb=d.channel_breakdown||{};
      const ck=Object.keys(cb);
      if(ck.length){
        echarts.init(document.getElementById('channels')).setOption({
          tooltip:{},grid:{left:60,right:20,top:20,bottom:30},
          xAxis:{type:'category',data:ck,axisLabel:{color:'#9aa3c0'}},
          yAxis:{type:'value',max:100,axisLabel:{color:'#9aa3c0'}},
          series:[{type:'bar',data:ck.map(k=>Math.round(cb[k]*100)),itemStyle:{color:'#5fd38a'}}]
        });
      } else { document.getElementById('channels').innerHTML='（无数据）'; }
    }
    load();
    </script>"""
    return HTMLResponse(_layout("可视化大屏", body + script))


@router.get("/region", response_class=HTMLResponse, summary="地域 IP 智能跳转（按地域返回分站内容，云罗优势）")
def region_page(region: str = "", request: Request = None):
    # 运行时按 IP/参数映射地域（GeoIP 可选，默认按参数/Header 回退）
    city = region or ""
    if not city and request is not None:
        fwd = request.headers.get("X-Forwarded-For", "")
        if fwd:
            city = fwd.split(",")[0].strip()
    from ..integrations.geo import CitySubstation

    sub = CitySubstation()
    result = sub.generate(city or "本地", {"name": "品牌", "industry": "服务"})
    import json

    body = (
        f"<div class='card'><h2>地域分站：{city or '默认'}</h2>"
        f"<pre>{json.dumps(result, ensure_ascii=False, indent=2)}</pre></div>"
    )
    return HTMLResponse(_layout("地域分站", body))

@router.get("/region/preview", summary="城市分站预览（G7：不写文件，返回全部页面内容）")
def region_preview(city: str = "北京", industry: str = "本地生活", precision_tier: str = "1km"):
    """G7 城市分站增强 + G8-E 三级商圈精度：一键预览分站页面内容（不写文件），返回 JSON。"""
    from ..integrations.geo import CitySubstation

    sub = CitySubstation()
    return sub.preview(city, {"name": "品牌", "industry": industry}, precision_tier=precision_tier)


@router.get("/ops", response_class=HTMLResponse, summary="运维监控面板（P5/G17 轻量版）")
def ops_page():
    body = """
    <div class="card"><h2>系统运维监控面板</h2>
    <p>应用健康、模块状态与关键指标。详细监控（Prometheus/Grafana）可在生产环境外接。</p>
    <div class="grid" id="ops"></div>
    <pre id="ops_detail"></pre></div>
    <script>
    async function load(){
      const mods=await (await api('/api/v1/admin/modules')).json();
      const h=await (await api('/healthz')).json();
      const box=document.getElementById('ops');
      box.innerHTML=(mods.modules||[]).map(m=>'<div class="mod"><h3>'+m.display_name+
        '</h3><div>key: '+m.key+'</div><div>动作: '+(m.actions||[]).join(', ')+'</div></div>').join('')||
        '<div class="mod">（无模块数据）</div>';
      document.getElementById('ops_detail').textContent='healthz: '+JSON.stringify(h)+
        '\\n模块数: '+((mods.modules||[]).length);
    }
    load();
    </script>"""
    return HTMLResponse(_layout("运维监控", body))


@router.get("/ops-dashboard", response_class=HTMLResponse, summary="运营数据看板（P9-D：漏斗/趋势/渠道 ECharts）")
def ops_dashboard_page():
    body = """
    <div class="card"><h2>运营数据看板</h2>
      <div id="kpis" class="grid"></div>
      <h2 style="margin-top:18px">转化漏斗</h2>
      <div id="funnel" class="chart"></div>
      <h2 style="margin-top:18px">趋势（曝光/点击/咨询/转化）</h2>
      <div id="trend" class="chart"></div>
      <h2 style="margin-top:18px">渠道分布</h2>
      <div id="channels" class="chart"></div>
      <h2 style="margin-top:18px">TOP 内容</h2>
      <div id="topc" class="grid"></div>
    </div>"""
    script = """
    <script>
    async function load(){
      const r=await api('/api/v1/ops/dashboard?merchant_id=1');
      if(!r.r.ok){document.getElementById('kpis').innerHTML='加载失败';return;}
      const d=r.j, sm=d.summary||{};
      document.getElementById('kpis').innerHTML=['exposure','clicks','consult','avg_rank'].map(k=>
        '<div class="mod"><b>'+k+'</b><br>'+(sm[k]??'-')+'</div>').join('');
      const fn=(d.funnel||[]).map(f=>({name:f.stage,value:f.value}));
      if(fn.length) echarts.init(document.getElementById('funnel')).setOption({
        tooltip:{},series:[{type:'funnel',data:fn,label:{color:'#e6e8f0'}}]
      });
      const tr=d.trend||{};
      const keys=['exposure','clicks','consult','convert'];
      echarts.init(document.getElementById('trend')).setOption({
        tooltip:{},legend:{data:keys,textStyle:{color:'#9aa3c0'}},
        grid:{left:60,right:20,top:30,bottom:30},
        xAxis:{type:'category',data:tr.days||[],axisLabel:{color:'#9aa3c0'}},
        yAxis:{type:'value',axisLabel:{color:'#9aa3c0'}},
        series:keys.map((k,i)=>({name:k,type:'line',data:tr[k]||[],itemStyle:{color:['#4f7cff','#5fd38a','#ffb454','#ff7a90'][i]}}))
      });
      const cb=d.channel_breakdown||{}; const ck=Object.keys(cb);
      if(ck.length) echarts.init(document.getElementById('channels')).setOption({
        tooltip:{},series:[{type:'pie',radius:'60%',data:ck.map(k=>({name:k,value:Math.round(cb[k]*100)})),
          label:{color:'#e6e8f0'}}]
      }); else document.getElementById('channels').innerHTML='（无数据）';
      document.getElementById('topc').innerHTML=(d.top_content||[]).slice(0,8).map(t=>
        '<div class="mod"><b>'+t.platform+'</b> · '+t.status+'<br>'+(t.content||'')+'</div>').join('')||'（暂无内容）';
    }
    load();
    </script>"""
    return HTMLResponse(_layout("运营数据看板", body + script))


@router.get("/map", response_class=HTMLResponse, summary="地域 IP 智能跳转矩阵（P6/N7 地图）")
def map_page():
    body = """
    <div class="card"><h2>地域 IP 智能跳转矩阵</h2>
      <p>按地域返回分站内容（云罗优势）。颜色越绿代表 AI 可见度越高。</p>
      <div id="grid" class="grid"></div>
    </div>
    <script>
    async function load(){
      const r=await api('/api/v1/analytics/region-matrix?merchant_id=1');
      if(!r.r.ok){document.getElementById('grid').innerHTML='加载失败';return;}
      const cs=r.j.cities||[];
      const box=document.getElementById('grid');
      if(!cs.length){box.innerHTML='（无数据）';return;}
      box.style.height='360px';
      const chart=echarts.init(box);
      chart.setOption({
        tooltip:{},grid:{left:90,right:30,top:20,bottom:30},
        xAxis:{type:'value',name:'可见度%',axisLabel:{color:'#9aa3c0'}},
        yAxis:{type:'category',data:cs.map(c=>c.city),axisLabel:{color:'#9aa3c0'}},
        series:[{type:'bar',data:cs.map(c=>Math.round((c.visibility||0)*100)),
          itemStyle:{color:'#5fd38a'},label:{show:true,position:'right',color:'#e6e8f0',
          formatter:p=>p.value+'%  #'+(cs[p.dataIndex].rank||'-')}}]
      });
    }
    load();
    </script>"""
    return HTMLResponse(_layout("地域矩阵", body))


@router.get("/heatmap", response_class=HTMLResponse, summary="AI 可见度热力图（ECharts，P6/N7）")
def heatmap_page():
    body = """
    <div class="card"><h2>AI 可见度热力图（平台 × 城市）</h2>
      <div id="hm" class="chart"></div>
    </div>
    <script>
    async function load(){
      const r=await api('/api/v1/analytics/heatmap?merchant_id=1');
      if(!r.r.ok){document.getElementById('hm').innerHTML='加载失败';return;}
      const ps=r.j.platforms||[],cs=r.j.cities||[],M=r.j.matrix||[];
      const data=[];let max=0;
      cs.forEach((city,i)=>(M[i]||[]).forEach((v,j)=>{const pct=Math.round(v*100);data.push([j,i,pct]);if(pct>max)max=pct;}));
      echarts.init(document.getElementById('hm')).setOption({
        tooltip:{position:'top'},
        grid:{left:80,right:20,top:20,bottom:40},
        xAxis:{type:'category',data:ps,axisLabel:{color:'#9aa3c0'}},
        yAxis:{type:'category',data:cs,axisLabel:{color:'#9aa3c0'}},
        visualMap:{min:0,max:max||100,calculable:true,orient:'horizontal',left:'center',bottom:0,inRange:{color:['#2a3358','#ffb454','#4f7cff']}},
        series:[{type:'heatmap',data:data,label:{show:true,color:'#fff',formatter:p=>p.value[2]}}]
      });
    }
    load();
    </script>"""
    return HTMLResponse(_layout("可见度热力图", body))


@router.get("/geo-optimize", response_class=HTMLResponse, summary="GEO 优化中心（P7-B: llms.txt + 优化方案）")
def geo_optimize_page():
    body = """
    <div class="card"><h2>llms.txt 自动生成</h2>
      <div class="row"><input id="url" placeholder="网站 URL（可选）"><button onclick="genLlms()">生成 llms.txt</button></div>
      <pre id="llms"></pre>
      <div id="deploy"></div>
    </div>
    <div class="card"><h2>优化方案推荐（一键执行）</h2>
      <button onclick="rec()">诊断并生成方案</button>
      <div id="rec"></div>
    </div>"""
    script = """
    <script>
    async function genLlms(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'optimization',action:'generate_llms_txt',payload:{site_url:url.value}})});if(!r.r.ok){return;}const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});const res=(p.j&&p.j.result&&p.j.result.result)||{};document.getElementById('llms').textContent=res.content||'';document.getElementById('deploy').innerHTML=(res.deploy_steps||[]).map(s=>'<div>'+s+'</div>').join('');}
    async function rec(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'optimization',action:'recommend_plan',payload:{}})});if(!r.r.ok){return;}const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});const res=(p.j&&p.j.result&&p.j.result.result)||{};let h='';(res.issues||[]).forEach(i=>h+='<div class="mod"><b>'+i.level+'</b> '+i.desc+'</div>');(res.plans||[]).forEach(pl=>{h+='<div class="mod"><b>方案:</b>'+pl.issue+'<br>'+(pl.steps||[]).join(' / ')+'<br><button onclick="runPlan('+JSON.stringify(JSON.stringify(pl.prefill)).replace(/"/g,'&quot;')+')">一键执行</button></div>';});document.getElementById('rec').innerHTML=h;}
    async function runPlan(p){const pf=JSON.parse(p);const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(pf)});const pr=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});alert('已跳转执行: '+pr.r.status);}
    </script>"""
    return HTMLResponse(_layout("GEO 优化中心", body + script))


@router.get("/distribution", response_class=HTMLResponse, summary="内容排期发布（P7-A: 队列/日历/智能排期）")
def distribution_page():
    body = """
    <div class="card"><h2>发布队列</h2>
      <div class="row"><button onclick="loadQ()">刷新队列</button><button class="alt" onclick="proc()">执行到期任务</button></div>
      <div id="q" class="grid"></div>
    </div>
    <div class="card"><h2>排期发布</h2>
      <div class="row"><input id="plat" placeholder="平台（抖音/小红书...）"><input id="cnt" placeholder="内容">
      <label><input type="checkbox" id="smart"> 智能排期</label>
      <button onclick="enq()">入队</button></div>
      <div id="eq" class="msg"></div>
    </div>"""
    script = """
    <script>
    async function loadQ(){const r=await api('/api/v1/distribution/queue?merchant_id=1');if(r.r.ok)document.getElementById('q').innerHTML=(r.j.tasks||[]).map(t=>'<div class="mod"><b>'+t.platform+'</b> · '+t.status+'<br>'+(t.content||'')+(t.error?'<br><span class=msg>'+t.error+'</span>':'')+'</div>').join('')||'空';}
    async function proc(){const r=await api('/api/v1/distribution/process',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({merchant_id:1})});document.getElementById('q').innerHTML=JSON.stringify(r.j);loadQ();}
    async function enq(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'distribution',action:'enqueue',payload:{smart:smart.checked,items:[{platform:plat.value,content:cnt.value}]}})});document.getElementById('eq').textContent='已入队: '+JSON.stringify(r.j.task_id);loadQ();}
    loadQ();
    </script>"""
    return HTMLResponse(_layout("内容排期发布", body + script))


@router.get("/location", response_class=HTMLResponse, summary="地理位置营销（P7-C: 商圈分析 + 地域投放）")
def location_page():
    body = """
    <div class="card"><h2>商圈圈选分析</h2>
      <button onclick="analyze()">分析当前城市商圈</button>
      <div id="dist" class="grid" style="margin-top:12px"></div>
    </div>
    <div class="card"><h2>地域投放管理</h2>
      <div class="row"><input id="rname" placeholder="区域名"><input id="rcontent" placeholder="定制内容主题">
      <select id="rp"><option value="high">高</option><option value="mid">中</option><option value="low">低</option></select>
      <button onclick="plan()">保存投放</button></div>
      <div id="rpmsg" class="msg"></div>
    </div>"""
    script = """
    <script>
    async function analyze(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'location_marketing',action:'analyze_district',payload:{}})});if(!r.r.ok){return;}const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});const d=(p.j.result&&p.j.result.result)||{};document.getElementById('dist').innerHTML='<div class=\"mod\">常住:'+(d.resident_population||0)+' 流动:'+(d.floating_population||0)+'</div><div class=\"mod\">消费:'+(d.consumption_power||'')+'</div><div class=\"mod\">业态:'+(d.main_business||[]).join(',')+'</div>';}
    async function plan(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'location_marketing',action:'plan_region_campaign',payload:{name:rname.value,content_theme:rcontent.value,priority:rp.value}})});if(!r.r.ok){document.getElementById('rpmsg').textContent='失败';return;}const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});document.getElementById('rpmsg').textContent='已保存: '+JSON.stringify(p.j.result&&p.j.result.result);}
    </script>"""
    return HTMLResponse(_layout("地理位置营销", body + script))


@router.get("/merchant", response_class=HTMLResponse, summary="商家自助门户（P8-B：配额用量 + 子账号管理）")
def merchant_page():
    body = """
    <div class="card"><h2>商家门户</h2>
      <div id="ov"></div>
    </div>
    <div class="card"><h2>子账号管理</h2>
      <div class="row"><input id="su" placeholder="子账号用户名"><input id="spw" placeholder="密码"><input id="sph" placeholder="手机(可选)">
        <button onclick="addSub()">新增子账号</button></div>
      <div id="smsg" class="msg"></div>
      <div id="subs" class="grid" style="margin-top:12px"></div>
    </div>"""
    script = """
    <script>
    function bar(label,used,lim){const max=Math.max(1,lim);const w=Math.max(4,Math.round(used/max*600));return '<div style="margin:6px 0"><span style="display:inline-block;width:120px;color:#9aa3c0">'+label+'</span><span style="display:inline-block;height:16px;width:'+w+'px;background:#4f7cff;border-radius:4px"></span><span style="margin-left:8px">'+used+' / '+lim+'</span></div>';}
    async function load(){
      const r=await api('/api/v1/tenant/overview'); if(!r.r.ok){document.getElementById('ov').innerHTML='加载失败';return;}
      const d=r.j; const u=d.usage;
      document.getElementById('ov').innerHTML='<div><b>'+d.merchant_name+'</b> (商家#'+d.merchant_id+')</div>'
        +bar('子账号',u.subaccount.used,u.subaccount.limit)
        +bar('平台账号',u.platform_account.used,u.platform_account.limit)
        +bar('知识库(MB)',u.kb_mb.used,u.kb_mb.limit)
        +'<div>GEO 优化频率档位: '+u.geo_freq+'</div>';
      document.getElementById('subs').innerHTML=(d.subaccounts||[]).map(x=>'<div class="mod">'+x.username+' · '+x.role+' · '+x.status+'</div>').join('')||'暂无子账号';
    }
    async function addSub(){
      const r=await api('/api/v1/tenant/subaccounts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:su.value,password:spw.value,phone:sph.value})});
      if(r.j&&r.j.code===-1){document.getElementById('smsg').textContent=r.j.message;return;}
      document.getElementById('smsg').textContent=r.r.ok?'已创建':'失败：'+(r.j?JSON.stringify(r.j):r.r.status);
      load();
    }
    load();
    </script>"""
    return HTMLResponse(_layout("商家门户", body + script))


@router.get("/crm", response_class=HTMLResponse, summary="CRM 线索 / 问答库 / 子账号（P6/N1-N3/N8）")
def crm_page():
    body = """
    <div class="card"><h2>线索归集</h2>
      <div class="row"><input id="contact" placeholder="联系方式（手机号/微信）">
      <select id="lv"><option value="high">高意向</option><option value="mid">中</option><option value="low">低</option></select>
      <button onclick="collect()">归集线索</button></div>
      <div id="cmsg" class="msg"></div>
      <div id="leads" class="grid" style="margin-top:12px"></div>
    </div>
    <div class="card"><h2>到期跟进提醒</h2><div id="remind"></div></div>
    <div class="card"><h2>商家标准问答库（AI 引用）</h2>
      <div class="row"><input id="q" placeholder="问题"><input id="a" placeholder="答案">
      <button class="alt" onclick="addFaq()">导入</button></div>
      <div id="faq" class="grid" style="margin-top:12px"></div>
    </div>"""
    script = """
    <script>
    async function collect(){const r=await api('/api/v1/leads/collect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({merchant_id:1,source:'网页',contact:contact.value,intent_level:lv.value})});document.getElementById('cmsg').textContent=r.r.ok?'已归集 #'+r.j.lead_id:'失败';loadLeads();}
    async function loadLeads(){const r=await api('/api/v1/leads/list?merchant_id=1');if(r.r.ok)document.getElementById('leads').innerHTML=(r.j.leads||[]).map(l=>'<div class="mod"><b>'+l.intent_level+'</b> · '+l.status+'<br>跟进人:'+(l.owner||'-')+'</div>').join('')||'暂无线索';}
    async function loadRemind(){const r=await api('/api/v1/leads/remind?merchant_id=1');if(r.r.ok)document.getElementById('remind').innerHTML=(r.j.due||[]).length?r.j.due.map(d=>'<div class="mod">线索#'+d.lead_id+' · '+d.intent_level+' 待跟进</div>').join(''):'<div class="mod ok">无到期提醒</div>';}
    async function addFaq(){const r=await api('/api/v1/instructions/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:'knowledge_asset',action:'manage_faq',payload:{items:[{q:q.value,a:a.value}]}})});if(r.r.ok){const p=await api('/api/v1/instructions/'+r.j.task_id+'/process',{method:'POST'});}loadFaq();}
    async function loadFaq(){const r=await api('/api/v1/knowledge/faq');if(r.r.ok)document.getElementById('faq').innerHTML=(r.j.faq_pairs||[]).map(f=>'<div class="mod"><b>'+f.q+'</b><p>'+(f.a||'')+'</p></div>').join('')||'暂无问答';}
    loadLeads();loadRemind();loadFaq();
    </script>"""
    return HTMLResponse(_layout("CRM", body + script))


@router.get("/business", response_class=HTMLResponse, summary="业务承接闭环（P3-D：会话→线索→数字员工/AI落地页/会议/方案）")
def business_page():
    body = """
    <div class="card"><h2>业务承接会话</h2>
      <p>模拟用户在 AI 高可见度下发起咨询。系统自动应答、归集线索并生成可承接的业务资产（闭环）。</p>
      <div class="row"><input id="msg" placeholder="例如：你们在本地有门店吗？我想合作，微信 geo_agent"><button onclick="send()">发送</button></div>
      <div id="bmsg" class="msg"></div>
      <div id="reply" class="card" style="display:none"></div>
    </div>
    <div class="card"><h2>推荐业务资产</h2><div id="assets" class="grid"></div></div>
    <div class="card"><h2>线索中台（承接结果）</h2><div id="leads" class="grid"></div></div>"""
    script = """
    <script>
    let SID='';
    async function send(){
      const m=msg.value.trim(); if(!m){return;}
      const r=await api('/api/v1/conversation/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m,merchant_id:1})});
      if(!r.r.ok){document.getElementById('bmsg').textContent='失败：'+(r.j?JSON.stringify(r.j):r.r.status);return;}
      const d=r.j; SID=d.session_id;
      document.getElementById('reply').style.display='block';
      document.getElementById('reply').innerHTML='<h3>客服应答</h3><p>'+(d.reply||'')+'</p>'+
        '<div class="msg">意向:'+(d.intent_level||'-')+' · 线索ID:'+(d.lead_id||'-')+' · 联系方式:'+(d.contact||'未留资')+'</div>';
      const recs=d.recommendations||[];
      const assets=d.assets||{};
      document.getElementById('assets').innerHTML=recs.map(k=>{
        const a=assets[k]||{}; let body=JSON.stringify(a,null,1); if(body.length>400)body=body.slice(0,400)+'…';
        return '<div class="mod"><h3>'+k+'</h3><pre>'+body+'</pre></div>';
      }).join('')||'（无推荐）';
      loadLeads();
    }
    async function loadLeads(){const r=await api('/api/v1/leads/list?merchant_id=1');if(r.r.ok)document.getElementById('leads').innerHTML=(r.j.leads||[]).map(l=>'<div class="mod"><b>'+(l.intent_level||'?')+'</b> · '+(l.status||'?')+'<br>跟进人:'+(l.owner||'-')+'</div>').join('')||'暂无线索';}
    loadLeads();
    </script>"""
    return HTMLResponse(_layout("业务承接闭环", body + script))


@router.get("/models", response_class=HTMLResponse, summary="模型管理（G1：大小模型API增删/部署/改设 + 各模块大/小模型选择）")
def models_page():
    body = """
    <div class="card"><h2>模型画像（大小模型 API）</h2>
      <p>新增 / 删除 / 启用停用（部署）/ 修改 / 测试任意模型 API；支持自定义（任意 OpenAI 兼容端点）。</p>
      <div class="row">
        <input id="pf_name" placeholder="名称">
        <select id="pf_provider"><option value="custom">custom(任意OpenAI兼容)</option><option value="doubao">doubao</option><option value="qwen">qwen</option><option value="deepseek">deepseek</option><option value="kimi">kimi</option><option value="wenxin">wenxin</option><option value="zhipu">zhipu</option><option value="hunyuan">hunyuan</option><option value="local">local(本地/边缘)</option><option value="mock">mock</option></select>
        <input id="pf_model" placeholder="model(如 gpt-4o-mini)">
      </div>
      <div class="row">
        <select id="pf_role"><option value="reasoning">大模型(reasoning)</option><option value="embedding">向量化(embedding)</option><option value="classification">分类(classification)</option><option value="cleaning">清洗(cleaning)</option><option value="validation">校验(validation)</option><option value="generation">小模型批量生成(generation)</option><option value="report">小模型报表(report)</option><option value="extraction">小模型抽取(extraction)</option><option value="translation">小模型翻译(translation)</option><option value="summarization">小模型摘要(summarization)</option></select>
        <select id="pf_tier"><option value="large">大模型</option><option value="small">小模型</option></select>
        <select id="pf_mode"><option value="api">API</option><option value="mcp">MCP</option></select>
        <select id="pf_status"><option value="active">启用</option><option value="disabled">停用</option></select>
      </div>
      <div class="row">
        <input id="pf_url" placeholder="base_url(自定义必填，如 http://host:8000/v1)" style="flex:2">
        <input id="pf_key" placeholder="api_key(留空用全局)" style="flex:2">
        <button onclick="savePf()">保存画像</button>
        <button class="alt" onclick="delPf()" id="dbtn" style="display:none">删除</button>
        <span id="pfmsg" class="msg"></span>
      </div>
      <div id="profiles" class="grid" style="margin-top:12px"></div>
    </div>
    <div class="card"><h2>各功能模块 · 大/小模型绑定总览（11 模块）</h2>
      <p>为每个模块分别选择<b>大模型</b>(推理) 与 <b>小模型</b>(分类/清洗/校验/向量化/抽取/翻译/摘要)，实现大小模型协同。</p>
      <div id="matrix"></div>
    </div>
    <div class="card"><h2>动态路由（大小脑架构）</h2>
      <p>按任务复杂度自动切换：复杂度 ≥ 阈值走<b>大模型</b>，否则锁定<b>小模型</b>（脏活给小模型、复杂推理给大模型）。</p>
      <div class="row">
        <input id="rt_threshold" type="number" step="0.05" min="0" max="1" placeholder="阈值(0-1)">
        <button onclick="setThreshold()">保存阈值</button>
        <span id="rtmsg" class="msg"></span>
      </div>
      <div class="row">
        <input id="rt_text" placeholder="输入任务文本预览路由" style="flex:2">
        <button onclick="previewRoute()">预览路由</button>
      </div>
      <pre id="rt_preview" class="msg"></pre>
    </div>"""
    script = """
    <script>
    let PROFILES=[];
    const PROVIDERS=['custom','doubao','qwen','deepseek','kimi','wenxin','zhipu','hunyuan','local','mock'];
    const MODULES=['knowledge_asset','insight_strategy','content_production','distribution','monitoring','optimization','compliance','system_admin','crm','location_marketing','business_conversion'];
    const MDISP={knowledge_asset:'知识资产',insight_strategy:'洞察策略',content_production:'内容生产',distribution:'分发',monitoring:'监测',optimization:'优化',compliance:'合规',system_admin:'系统管理',crm:'线索CRM',location_marketing:'地域营销',business_conversion:'业务承接'};
    async function load(){
      const r=await api('/api/v1/model-profiles'); PROFILES=r.j||[];
      document.getElementById('profiles').innerHTML=PROFILES.map(p=>{
        const st=p.status==='active'?'<span class="ok">启用</span>':'停用';
        return '<div class="mod"><b>'+(p.name||p.module)+'</b> ['+(p.role||'reasoning')+'] '+p.provider+'/'+(p.model||'?')+' · '+p.tier+' · '+st+
          '<br>模块:'+(p.module||'全局')+(p.is_default?' [默认]':'')+
          '<br><button class="alt" onclick="editPf('+p.id+')">编辑</button> <button class="alt" onclick="testPf('+p.id+')">测试</button> <button class="alt" onclick="togglePf('+p.id+',\\''+(p.status==='active'?'disabled':'active')+'\\')">'+(p.status==='active'?'停用':'启用')+'</button></div>';
      }).join('')||'暂无画像';
      drawMatrix();
    }
    async function savePf(){
      const id=document.getElementById('dbtn').style.display==='inline-block'?EDIT_ID:null;
      const body={name:pf_name.value,provider:pf_provider.value,model:pf_model.value,role:pf_role.value,tier:pf_tier.value,deploy_mode:pf_mode.value,status:pf_status.value,base_url:pf_url.value,api_key:pf_key.value};
      let r;
      if(id){r=await api('/api/v1/model-profiles/'+id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
      else{r=await api('/api/v1/model-profiles',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
      document.getElementById('pfmsg').textContent=r.r.ok?'已保存':'失败：'+(r.j?JSON.stringify(r.j):r.r.status);
      EDIT_ID=null; document.getElementById('dbtn').style.display='none'; load();
    }
    let EDIT_ID=null;
    async function editPf(id){const p=PROFILES.find(x=>x.id===id); if(!p)return;
      EDIT_ID=id; document.getElementById('dbtn').style.display='inline-block';
      pf_name.value=p.name||''; pf_provider.value=p.provider; pf_model.value=p.model||''; pf_role.value=p.role||'reasoning'; pf_tier.value=p.tier; pf_mode.value=p.deploy_mode; pf_status.value=p.status||'active'; pf_url.value=p.base_url||''; pf_key.value='';
    }
    async function delPf(){if(!EDIT_ID)return; const r=await api('/api/v1/model-profiles/'+EDIT_ID,{method:'DELETE'}); document.getElementById('pfmsg').textContent=r.r.ok?'已删除':'失败'; EDIT_ID=null; document.getElementById('dbtn').style.display='none'; load();}
    async function testPf(id){const r=await api('/api/v1/model-profiles/'+id+'/test',{method:'POST'}); document.getElementById('pfmsg').textContent='测试: '+JSON.stringify(r.j);}
    async function togglePf(id,st){const r=await api('/api/v1/model-profiles/'+id+'/status',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:st})}); document.getElementById('pfmsg').textContent=r.r.ok?'已'+(st==='active'?'启用':'停用'):'失败'; load();}
    function drawMatrix(){
      const box=document.getElementById('matrix');
      const large=PROFILES.filter(p=>p.tier!=='small');
      const small=PROFILES.filter(p=>p.tier==='small');
      let h='<div class="grid">';
      for(const m of MODULES){
        const lr=large.filter(p=>p.module===m);
        const sr=small.filter(p=>p.module===m);
        h+='<div class="mod"><h3>'+(MDISP[m]||m)+' <small style="color:#9aa3c0">'+m+'</small></h3>';
        h+='<div class="row"><select id="L_'+m+'">'+(lr.length?'':'<option value="">— 大模型 —</option>')+lr.map(p=>'<option value="'+p.id+'">'+(p.name||p.provider)+'/'+p.model+'</option>').join('')+'</select><button class="alt" onclick="bindL(\\''+m+'\\')">绑大模型</button></div>';
        h+='<div class="row"><select id="S_'+m+'">'+(sr.length?'':'<option value="">— 小模型 —</option>')+sr.map(p=>'<option value="'+p.id+'">'+(p.name||p.provider)+'/'+p.model+'</option>').join('')+'</select><button class="alt" onclick="bindS(\\''+m+'\\')">绑小模型</button></div>';
        h+='</div>';
      }
      h+='</div>'; box.innerHTML=h;
    }
    async function bindL(m){const id=document.getElementById('L_'+m).value; if(!id)return; const r=await api('/api/v1/model-profiles/bind',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile_id:Number(id),module:m,role:'reasoning'})}); document.getElementById('pfmsg').textContent='大模型已绑定 '+m; load();}
    async function bindS(m){const id=document.getElementById('S_'+m).value; if(!id)return; const roles=['classification','cleaning','validation','embedding','generation','report','extraction','translation','summarization']; for(const role of roles){await api('/api/v1/model-profiles/bind',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile_id:Number(id),module:m,role:role})});} document.getElementById('pfmsg').textContent='小模型已绑定(分类/清洗/校验/向量化/生成/报表/抽取/翻译/摘要) '+m; load();}
    async function setThreshold(){const v=parseFloat(document.getElementById('rt_threshold').value); if(isNaN(v))return; const r=await api('/api/v1/model-router/threshold',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({threshold:v})}); document.getElementById('rtmsg').textContent='阈值已设为 '+r.j.threshold; load();}
    async function previewRoute(){const t=document.getElementById('rt_text').value; const r=await api('/api/v1/model-router/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({task:{text:t},module_key:''})}); document.getElementById('rt_preview').textContent=JSON.stringify(r.j,null,2);}
    load();
    </script>"""
    return HTMLResponse(_layout("模型管理", body + script))

@router.get("/api-docs", response_class=HTMLResponse, summary="企业集成 API 文档（G7-7）")
def api_docs_page():
    body = """
    <div class="card"><h2>企业 API 集成文档</h2>
      <p>标准化 API 接口，打通企业 CRM/ERP 等内部系统。所有接口均需认证（API Key 或 Session）。</p>
      <h3>基础信息</h3>
      <ul>
        <li><b>Base URL：</b> <code>/api/v1</code></li>
        <li><b>认证：</b> Session Cookie（登录后自动注入）或 API Key（Header: <code>X-API-Key</code>）</li>
        <li><b>响应格式：</b> JSON</li>
        <li><b>完整 Swagger 文档：</b> <a href="/docs" target="_blank">/docs</a>（自动生成）</li>
      </ul>
      <h3>核心接口速查</h3>
      <table style="width:100%;border-collapse:collapse">
        <tr><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">模块</th><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">接口</th><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">说明</th></tr>
        <tr><td style="padding:4px">知识库</td><td><code>POST /knowledge</code></td><td>上传/更新品牌知识库</td></tr>
        <tr><td style="padding:4px">关键词</td><td><code>POST /analytics/keyword-export</code></td><td>关键词挖掘报表导出</td></tr>
        <tr><td style="padding:4px">内容生产</td><td><code>POST /editorial/draft</code></td><td>创建内容草稿</td></tr>
        <tr><td style="padding:4px">内容审核</td><td><code>POST /editorial/{id}/approve</code></td><td>审核通过</td></tr>
        <tr><td style="padding:4px">分发</td><td><code>POST /distribution/one-click</code></td><td>一键多渠道分发</td></tr>
        <tr><td style="padding:4px">监测</td><td><code>POST /analytics/visibility</code></td><td>AI 可见度监测</td></tr>
        <tr><td style="padding:4px">竞品</td><td><code>GET /analytics/competitor-compare</code></td><td>竞品 AI 曝光对比</td></tr>
        <tr><td style="padding:4px">预警</td><td><code>POST /sentiment/scan</code></td><td>负面舆情扫描</td></tr>
        <tr><td style="padding:4px">Webhook</td><td><code>POST /webhook/subscribe</code></td><td>订阅事件回调</td></tr>
        <tr><td style="padding:4px">模型管理</td><td><code>GET /model-profiles</code></td><td>模型画像 CRUD</td></tr>
        <tr><td style="padding:4px">动态路由</td><td><code>POST /model-router/preview</code></td><td>复杂度路由预览</td></tr>
      </table>
      <h3>Webhook 事件类型</h3>
      <table style="width:100%;border-collapse:collapse">
        <tr><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">事件</th><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">触发时机</th><th style="text-align:left;padding:6px;border-bottom:2px solid #3b82f6">Payload 示例</th></tr>
        <tr><td style="padding:4px"><code>order</code></td><td>订单创建</td><td><code>{"order_id":1,"amount":99}</code></td></tr>
        <tr><td style="padding:4px"><code>lead</code></td><td>新线索</td><td><code>{"lead_id":1,"intent":"high"}</code></td></tr>
        <tr><td style="padding:4px"><code>compliance</code></td><td>合规拦截</td><td><code>{"text_hash":"abc","hits":["极限词"]}</code></td></tr>
        <tr><td style="padding:4px"><code>publish</code></td><td>内容发布</td><td><code>{"article_id":"xx","platform":"知乎"}</code></td></tr>
        <tr><td style="padding:4px"><code>alert</code></td><td>负面预警</td><td><code>{"brand":"XX","sentiment":"negative"}</code></td></tr>
      </table>
      <h3>对接示例（cURL）</h3>
      <pre style="background:#1e293b;color:#e2e8f0;padding:12px;border-radius:8px;overflow-x:auto;font-size:13px">curl -X POST https://your-domain.com/api/v1/webhook/subscribe \\
  -H "Content-Type: application/json" \\
  -d '{"url":"https://your-crm.com/webhook","events":"lead,order","secret":"your-secret"}'

curl -X POST https://your-domain.com/api/v1/webhook/dispatch \\
  -H "Content-Type: application/json" \\
  -d '{"event_type":"lead","payload":{"lead_id":1,"intent":"high"}}'</pre>
    </div>"""
    return HTMLResponse(_layout("企业集成 API 文档", body))
