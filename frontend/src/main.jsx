import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { BookOpen, CalendarDays, Check, CheckCircle2, ChevronDown, CircleAlert, ClipboardCheck, Clock3, DoorOpen, FileText, GraduationCap, LogOut, Plus, RefreshCw, Search, ShieldCheck, Users, X } from 'lucide-react';
import './styles.css';

const PERIODS = [1,2,3,4,5,6,7,8];
const PERIOD_TIMES = {1:'8:00–8:45',2:'8:45–9:30',3:'9:50–10:35',4:'10:35–11:20',5:'11:40–12:25',6:'12:25–1:10',7:'2:00–2:45',8:'2:45–3:30'};
const emptyTeacher = () => ({name:'',dept:'',periods:{'1':'','2':'','3':'','4':'','5':'','6':'','7':'','8':''}});

function App(){
  const [session,setSession] = useState(null), [setup,setSetup] = useState(null), [loading,setLoading] = useState(true);
  const [teachers,setTeachers] = useState([]), [day,setDay] = useState({requests:[],substitutions:[]});
  const [tab,setTab] = useState('roll'), [query,setQuery] = useState(''), [toast,setToast] = useState(''), [busy,setBusy] = useState(false);
  const [login,setLogin] = useState({username:'',password:''}), [setupForm,setSetupForm] = useState({setup_key:'',username:'',password:''}), [authError,setAuthError] = useState('');
  const [report,setReport] = useState(null), [reportForm,setReportForm] = useState({reporter:'',reason:''});
  const [teacherForm,setTeacherForm] = useState(emptyTeacher()), [editing,setEditing] = useState(null);
  const [verifiers,setVerifiers] = useState({}), [coverChoices,setCoverChoices] = useState({});
  const notify = (s) => {setToast(s); window.setTimeout(()=>setToast(''),3200)};
  const api = useCallback(async (url, options={}) => {
    const headers = {'Content-Type':'application/json', ...(options.headers||{})};
    if(options.method && options.method !== 'GET' && session?.csrf_token) headers['X-CSRF-Token']=session.csrf_token;
    const response = await fetch(url,{credentials:'same-origin',...options,headers});
    let data={}; try{data=await response.json()}catch{}
    if(!response.ok) throw new Error(data.error || data.message || `Request failed (${response.status})`);
    return data;
  },[session?.csrf_token]);
  const loadData = useCallback(async()=>{
    const [staff,today] = await Promise.all([api('/api/teachers'),api('/api/day')]); setTeachers(staff); setDay(today);
  },[api]);
  const boot = useCallback(async()=>{
    setLoading(true);
    try{
      const [s,st] = await Promise.all([api('/api/session'),api('/api/setup-status').catch(e=>({database_ready:false,message:e.message}))]);
      setSetup(st); setSession(s);
      if(s.authenticated){ await loadData(); }
    }catch(e){setSetup({database_ready:false,message:e.message});}
    finally{setLoading(false)}
  },[api,loadData]);
  useEffect(()=>{boot()},[boot]);
  const refresh = async()=>{try{await loadData()}catch(e){if(e.message.includes('Authentication'))setSession(s=>({...s,authenticated:false}));else notify(e.message)}};
  const signIn = async(e)=>{e.preventDefault();setAuthError('');setBusy(true);try{const d=await api('/api/login',{method:'POST',body:JSON.stringify(login)});setSession(s=>({...s,authenticated:true,username:d.username,role:d.role,csrf_token:d.csrf_token}));await loadData()}catch(e){setAuthError(e.message)}finally{setBusy(false)}};
  const firstSetup = async(e)=>{e.preventDefault();setAuthError('');setBusy(true);try{await api('/api/setup',{method:'POST',body:JSON.stringify(setupForm)});notify('Administrator created. Sign in to continue.');setSetup(s=>({...s,needs_setup:false}));setSetupForm({setup_key:'',username:setupForm.username,password:''})}catch(e){setAuthError(e.message)}finally{setBusy(false)}};
  const signOut = async()=>{try{await api('/api/logout',{method:'POST',body:'{}'})}catch{}setSession(s=>({...s,authenticated:false,username:null,role:null}));setTeachers([]);setDay({requests:[],substitutions:[]});setTab('roll')};
  const requestFor = id => day.requests.filter(r=>Number(r.teacher_id)===Number(id)).sort((a,b)=>new Date(b.filed_at)-new Date(a.filed_at))[0]||null;
  const statusFor = id => {const r=requestFor(id);if(r?.status==='pending')return 'pending';if(r?.status==='verified')return 'leave';if(day.substitutions.some(s=>Number(s.substitute_id)===Number(id)))return 'covering';return 'present'};
  const subFor = (teacherId,period)=>day.substitutions.find(s=>Number(s.teacher_id)===Number(teacherId)&&Number(s.period)===Number(period));
 const eligible = (absentId, p) => {
  const absent = teachers.find(
    t => Number(t.id) === Number(absentId)
  );

  if (!absent) return [];

  return teachers
    .filter(t =>
      Number(t.id) !== Number(absentId) &&
      statusFor(t.id) === 'present' &&
      !t.periods[String(p)] &&
      !day.substitutions.some(s =>
        Number(s.substitute_id) === Number(t.id) &&
        Number(s.period) === Number(p)
      )
    )
    .sort((a, b) => {
      const aSameDept = a.dept === absent.dept ? 0 : 1;
      const bSameDept = b.dept === absent.dept ? 0 : 1;

      return aSameDept - bSameDept ||
        a.name.localeCompare(b.name);
    });
};
  const stats = useMemo(()=>teachers.reduce((a,t)=>{a[statusFor(t.id)]++;return a},{present:0,pending:0,leave:0,covering:0}),[teachers,day]);
  const filtered = teachers.filter(t=>`${t.name} ${t.dept}`.toLowerCase().includes(query.toLowerCase()));
  const reportAbsence = async(e)=>{e.preventDefault();try{await api('/api/leave',{method:'POST',body:JSON.stringify({teacher_id:report.id,...reportForm})});setReport(null);setReportForm({reporter:'',reason:''});await refresh();notify('Absence reported. A different colleague must verify it.')}catch(e){notify(e.message)}};
  const verify = async(id)=>{try{await api(`/api/leave/${id}/verify`,{method:'POST',body:JSON.stringify({verifier:(verifiers[id]||'').trim()})});await refresh();notify('Absence verified')}catch(e){notify(e.message)}};
  const reject = async(id)=>{if(!window.confirm('Reject this absence report?'))return;try{await api(`/api/leave/${id}/reject`,{method:'POST',body:'{}'});await refresh();notify('Report rejected')}catch(e){notify(e.message)}};
  const assign = async(teacherId,period)=>{const substitute_id=coverChoices[`${teacherId}-${period}`];if(!substitute_id){notify('Choose a substitute first');return}try{await api('/api/substitutions',{method:'POST',body:JSON.stringify({teacher_id:teacherId,period,substitute_id:Number(substitute_id)})});await refresh();notify('Class cover assigned')}catch(e){notify(e.message)}};
  const saveTeacher = async(e)=>{e.preventDefault();try{const body={...teacherForm,periods:Object.fromEntries(PERIODS.map(p=>[String(p),teacherForm.periods[String(p)]||null]))};await api(editing?`/api/teachers/${editing}`:'/api/teachers',{method:editing?'PUT':'POST',body:JSON.stringify(body)});setTeacherForm(emptyTeacher());setEditing(null);await refresh();notify('Staff record saved')}catch(e){notify(e.message)}};
  const editTeacher = t=>{setEditing(t.id);setTeacherForm({name:t.name,dept:t.dept,periods:{...t.periods}});window.scrollTo({top:0,behavior:'smooth'})};
  const removeTeacher = async(id)=>{if(!window.confirm('Remove this teacher from the active roster? Historical records will be preserved.'))return;try{await api(`/api/teachers/${id}`,{method:'DELETE'});await refresh();notify('Teacher removed from active roster')}catch(e){notify(e.message)}};

  if(loading)return <div className="center-screen"><div className="spinner"/><p>Opening the staff register…</p></div>;
  if(!session?.authenticated){
    const needsSetup=setup?.database_ready&&setup?.needs_setup&&setup?.setup_enabled;
    return <div className="auth-page"><div className="auth-card"><div className="brand-mark"><BookOpen size={25}/></div><p className="eyebrow">SCHOOL ADMINISTRATION</p><h1>The Staff Register</h1><p className="muted">A clear, reliable record of attendance and class cover.</p>
      {!setup?.database_ready&&<div className="alert"><CircleAlert size={18}/><span>Could not connect to the application database. Check the server configuration, then reload this page.</span></div>}
      {needsSetup?<><h2>Initial setup</h2><p className="muted small">Create the first administrator account. This is a one-time step.</p><form onSubmit={firstSetup} className="stack"><Field label="Setup key"><input type="password" required value={setupForm.setup_key} onChange={e=>setSetupForm({...setupForm,setup_key:e.target.value})}/></Field><Field label="Administrator username"><input required autoComplete="username" value={setupForm.username} onChange={e=>setSetupForm({...setupForm,username:e.target.value})}/></Field><Field label="Password (at least 12 characters)"><input type="password" minLength="12" required autoComplete="new-password" value={setupForm.password} onChange={e=>setSetupForm({...setupForm,password:e.target.value})}/></Field>{authError&&<p className="error-text">{authError}</p>}<button className="btn primary full" disabled={busy}>Create administrator</button></form></>:<><h2>Welcome back</h2><form onSubmit={signIn} className="stack"><Field label="Username"><input autoComplete="username" required value={login.username} onChange={e=>setLogin({...login,username:e.target.value})}/></Field><Field label="Password"><input type="password" autoComplete="current-password" required value={login.password} onChange={e=>setLogin({...login,password:e.target.value})}/></Field>{authError&&<p className="error-text">{authError}</p>}<button className="btn primary full" disabled={busy}>Sign in</button></form></>}
      <p className="auth-foot">Staff attendance · Absence verification · Class cover</p></div></div>
  }

  const pending = day.requests.filter(r=>r.status==='pending');
  const absent = day.requests.filter(r=>r.status==='verified');
  const dateLabel = new Date(`${day.date||new Date().toISOString().slice(0,10)}T12:00:00`).toLocaleDateString('en-IN',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
  return <div className="app-shell"><header className="topbar"><div className="brand"><div className="brand-mark small-mark"><BookOpen size={21}/></div><div><strong>The Staff Register</strong><span>School attendance & class cover</span></div></div><div className="top-actions"><span className="user-chip"><span className="online-dot"/>{session.username}{session.role==='admin'?' · Admin':''}</span><button className="icon-btn" title="Refresh data" onClick={refresh}><RefreshCw size={17}/></button><button className="icon-btn" title="Sign out" onClick={signOut}><LogOut size={17}/></button></div></header>
    <main className="main-content"><div className="page-heading"><div><p className="eyebrow">DAILY REGISTER</p><h1>Good {new Date().getHours()<12?'morning':new Date().getHours()<17?'afternoon':'evening'}.</h1><p className="muted">Here is your school staff overview for today.</p></div><div className="date-chip"><CalendarDays size={18}/><span>{dateLabel}</span></div></div>
    <section className="stats-grid"><Stat icon={<Users/>} label="On duty" value={stats.present} tone="green"/><Stat icon={<Clock3/>} label="Awaiting verification" value={stats.pending} tone="gold"/><Stat icon={<CircleAlert/>} label="On leave" value={stats.leave} tone="red"/><Stat icon={<ClipboardCheck/>} label="Covering classes" value={stats.covering} tone="blue"/></section>
    <nav className="tabs">{[['roll','Staff roll',Users],['verify','Absence verification',ShieldCheck],['cover','Class cover',GraduationCap],...(session.role==='admin'?[['staff','Manage staff',FileText]]:[])].map(([key,label,Icon])=><button key={key} className={`tab ${tab===key?'active':''}`} onClick={()=>setTab(key)}><Icon size={17}/>{label}{key==='verify'&&pending.length>0&&<span className="tab-count">{pending.length}</span>}</button>)}</nav>
    {tab==='roll'&&<section className="panel"><div className="panel-head"><div><h2>Today's staff roll</h2><p className="muted">Report an absence or check a teacher's current status.</p></div><button className="btn subtle" onClick={refresh}><RefreshCw size={15}/> Refresh</button></div><div className="search-wrap"><Search size={17}/><input placeholder="Search teacher or department…" value={query} onChange={e=>setQuery(e.target.value)}/></div>{filtered.length===0?<Empty title="No staff found" detail="Try another name or department."/>:<div className="staff-grid">{filtered.map(t=><StaffCard key={t.id} teacher={t} status={statusFor(t.id)} request={requestFor(t.id)} covering={day.substitutions.find(s=>Number(s.substitute_id)===Number(t.id))} onReport={()=>{setReport(t);setReportForm({reporter:'',reason:''})}}/> )}</div>}</section>}
    {tab==='verify'&&<section className="panel"><div className="panel-head"><div><h2>Absence verification</h2><p className="muted">A different colleague must verify each absence report.</p></div><span className="count-pill">{pending.length} pending</span></div>{pending.length===0?<Empty title="All caught up" detail="There are no absence reports waiting for verification."/>:<div className="record-list">{pending.map(r=><article className="record-card" key={r.id}><div className="record-icon amber"><Clock3/></div><div className="record-main"><div className="record-title">{r.teacher_name}<span className="status-badge pending">Pending</span></div><p className="muted small">Reported by <strong>{r.reporter}</strong>{r.reason?` · ${r.reason}`:''}</p><div className="verify-controls"><input placeholder="Name of verifying colleague" value={verifiers[r.id]||''} onChange={e=>setVerifiers({...verifiers,[r.id]:e.target.value})}/><button className="btn primary" onClick={()=>verify(r.id)}><Check size={16}/> Verify</button><button className="btn danger-outline" onClick={()=>reject(r.id)}>Reject</button></div></div></article>)}</div>}</section>}
    {tab==='cover'&&<section className="panel"><div className="panel-head"><div><h2>Class cover</h2><p className="muted">Verified absences and available same-department substitutes.</p></div><span className="count-pill">{absent.length} absent</span></div>{absent.length===0?<Empty title="No verified absences" detail="Class cover will appear here after an absence has been verified."/>:PERIODS.map(p=>{const rows=absent.map(r=>({r,t:teachers.find(t=>Number(t.id)===Number(r.teacher_id))})).filter(x=>x.t?.periods[String(p)]);if(!rows.length)return null;return <div className="period-section" key={p}><div className="period-heading"><h3>Period {p}</h3><span>{PERIOD_TIMES[p]}</span></div>{rows.map(({r,t})=>{const sub=subFor(t.id,p);const options=eligible(t.id,p);return <div className="cover-row" key={`${t.id}-${p}`}><div className="cover-info"><strong>{t.periods[String(p)]}</strong><span>{t.name} · {t.dept}</span></div><div className="cover-action">{sub?<span className="assigned"><CheckCircle2 size={16}/>{sub.substitute_name} assigned</span>:<><select value={coverChoices[`${t.id}-${p}`]||''} onChange={e=>setCoverChoices({...coverChoices,[`${t.id}-${p}`]:e.target.value})}><option value="">Choose available substitute</option>{options.map(o=><option key={o.id} value={o.id}>{o.name}</option>)}</select><button className="btn primary" disabled={!options.length} onClick={()=>assign(t.id,p)}>Assign</button>{!options.length&&<small className="muted">No eligible teacher available.</small>}</>}</div></div>})}</div>})}</section>}
    {tab==='staff'&&session.role==='admin'&&<section className="panel"><div className="panel-head"><div><h2>Manage staff</h2><p className="muted">Update the roster and timetable. Changes are saved to the database.</p></div><span className="count-pill">{teachers.length} active</span></div><form className="teacher-form" onSubmit={saveTeacher}><h3>{editing?'Edit staff member':'Add a staff member'}</h3><div className="form-grid"><Field label="Full name"><input required maxLength="100" value={teacherForm.name} onChange={e=>setTeacherForm({...teacherForm,name:e.target.value})}/></Field><Field label="Department"><input required maxLength="100" placeholder="e.g. Mathematics" value={teacherForm.dept} onChange={e=>setTeacherForm({...teacherForm,dept:e.target.value})}/></Field></div><p className="label-text">Timetable · leave blank if free</p><div className="period-form-grid">{PERIODS.map(p=><Field key={p} label={`Period ${p}`}><input value={teacherForm.periods[String(p)]||''} placeholder="Free" onChange={e=>setTeacherForm({...teacherForm,periods:{...teacherForm.periods,[String(p)]:e.target.value}})}/></Field>)}</div><div className="form-actions"><button className="btn primary"><Plus size={16}/>{editing?'Save changes':'Add staff member'}</button>{editing&&<button type="button" className="btn subtle" onClick={()=>{setEditing(null);setTeacherForm(emptyTeacher())}}>Cancel</button>}</div></form><div className="admin-list">{teachers.map(t=><article className="admin-staff-row" key={t.id}><div className="avatar">{t.name.split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase()}</div><div className="admin-staff-info"><strong>{t.name}</strong><span>{t.dept}</span><small>{PERIODS.map(p=>`P${p}: ${t.periods[String(p)]||'Free'}`).join(' · ')}</small></div><div className="row-actions"><button className="btn subtle" onClick={()=>editTeacher(t)}>Edit</button><button className="btn danger-outline" onClick={()=>removeTeacher(t.id)}>Remove</button></div></article>)}</div></section>}
    <footer className="footer"><span><ShieldCheck size={15}/> School staff records are stored securely on the server.</span><span>All times follow school local time.</span></footer></main>
    {report&&<div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)setReport(null)}}><div className="modal"><div className="modal-head"><div><p className="eyebrow">REPORT ABSENCE</p><h2>{report.name}</h2><p className="muted">{report.dept}</p></div><button className="icon-btn" onClick={()=>setReport(null)}><X size={19}/></button></div><form onSubmit={reportAbsence} className="stack"><Field label="Your name (reporter)"><input required value={reportForm.reporter} onChange={e=>setReportForm({...reportForm,reporter:e.target.value})} placeholder="Enter your full name"/></Field><Field label="Reason (optional)"><textarea rows="3" maxLength="500" value={reportForm.reason} onChange={e=>setReportForm({...reportForm,reason:e.target.value})} placeholder="Add a short note…"/></Field><div className="alert info"><ShieldCheck size={17}/><span>A second colleague will need to verify this report before class cover can be assigned.</span></div><div className="modal-actions"><button type="button" className="btn subtle" onClick={()=>setReport(null)}>Cancel</button><button className="btn primary">Submit report</button></div></form></div></div>}
    {toast&&<div className="toast"><CheckCircle2 size={18}/>{toast}</div>}
  </div>
}
function Field({label,children}){return <label className="field"><span>{label}</span>{children}</label>}
function Stat({icon,label,value,tone}){return <div className="stat-card"><div className={`stat-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div></div>}
function Empty({title,detail}){return <div className="empty-state"><div className="empty-icon"><ClipboardCheck size={23}/></div><strong>{title}</strong><p>{detail}</p></div>}
function StaffCard({teacher,status,request,covering,onReport}){const config={present:['Present','green'],pending:['Pending verification','gold'],leave:['On leave','red'],covering:['Covering a class','blue']}[status];return <article className="staff-card"><div className="staff-card-top"><div className="avatar">{teacher.name.split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase()}</div><span className={`status-badge ${config[1]}`}><span className="badge-dot"/>{config[0]}</span></div><h3>{teacher.name}</h3><p className="staff-dept">{teacher.dept}</p>{status==='pending'&&request&&<p className="status-detail">Reported by {request.reporter}; awaiting a colleague's verification.</p>}{status==='leave'&&<p className="status-detail">Absence verified{request?.verifier?` by ${request.verifier}`:''}.</p>}{status==='covering'&&covering&&<p className="status-detail">Covering Period {covering.period} for {covering.teacher_name}.</p>}<div className="timetable">{PERIODS.map(p=><div key={p} className={`period-cell ${teacher.periods[String(p)]?'occupied':''}`} title={teacher.periods[String(p)]||'Free'}><span>P{p}</span><strong>{teacher.periods[String(p)]?'•':'—'}</strong></div>)}</div>{status==='present'?<button className="btn report-btn" onClick={onReport}><CircleAlert size={15}/> Report absence</button>:<div className="card-bottom-note">{status==='pending'?'Awaiting verification':status==='leave'?'Absence verified':'Cover assignment active'}</div>}</article>}

createRoot(document.getElementById('root')).render(<React.StrictMode><App/></React.StrictMode>);
