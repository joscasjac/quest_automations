import {Component,useEffect,useState,type ReactNode} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,Navigate} from 'react-router-dom';
import {Workflows,WorkflowBuilderPage} from './app/Workflows';
import {DescribePage} from './app/Describe';
import {Input,Button} from './components/ui';
import {Icon} from './components/icons';
import icon from './questflows/icons/automations.svg';
import {request} from './adapter/api';
import {__,loadTranslations} from './lib/i18n';
import './index.css';
import './questflows/dialog.js';
function Appearance(){
 const [theme,setTheme]=useState<'light'|'dark'>(()=>{
  try{return localStorage.getItem('quest-automations-theme')==='dark'?'dark':'light'}catch{return 'light'}
 });
 useEffect(()=>{
  document.documentElement.dataset.theme=theme;
  try{localStorage.setItem('quest-automations-theme',theme)}catch{/* Theme still works when browser storage is unavailable. */}
 },[theme]);
 return <header className="qf-bar"><div className="qf-bar-in">
  <span className="qf-brand cursor-default"><img src={icon} alt=""/>{__('Quest Automations')}</span>
  <span className="qf-sp"/>
  <a href="/desk" className="flex items-center gap-1.5 whitespace-nowrap text-sm text-neutral-500 transition-colors hover:text-white"><Icon name="back"/><span className="max-sm:sr-only">{__('Back to ERPNext')}</span></a>
  <div role="group" aria-label={__('Appearance')} className="flex items-center gap-0.5 rounded-full border border-edge p-0.5">{(['light','dark'] as const).map(value=>{const label=value==='light'?__('Light mode'):__('Dark mode');return <button key={value} type="button" aria-pressed={theme===value} aria-label={label} title={label} onClick={()=>setTheme(value)} className={`icon-btn h-7 w-7 ${theme===value?'bg-raised text-white':''}`}><Icon name={value==='light'?'sun':'moon'} size={15}/></button>})}</div>
 </div></header>
}
/** A mistake in one page shows a message with a way out, never an empty screen. */
class PageGuard extends Component<{children:ReactNode},{failed:boolean}>{
 state={failed:false};
 static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?<main className="mx-auto mt-[15vh] max-w-md space-y-4 px-6"><h1 className="qf-title">{__('This page could not be shown')}</h1><p className="text-sm text-neutral-500">{__('Your automations keep running. Reload to try again.')}</p><Button variant="primary" onClick={()=>location.reload()}>{__('Reload')}</Button></main>:this.props.children}
}
function App(){
 const [connected,setConnected]=useState(false);const [token,setToken]=useState(sessionStorage.getItem('automation-token')??'');const [error,setError]=useState('');
 async function connect(){sessionStorage.setItem('automation-token',token);try{await request('connection');setConnected(true);setError('')}catch(e){setError((e as Error).message)}}
 useEffect(()=>{if(token||(window as any).automationFrappe)connect();const show=(e:Event)=>setError((e as CustomEvent).detail);window.addEventListener('automation-error',show);return()=>window.removeEventListener('automation-error',show)},[]);
 if(!connected)return <main className="mx-auto mt-[15vh] max-w-md space-y-5 px-6"><h1 className="qf-title">{__('ERPNext Automations')}</h1><form className="space-y-4" onSubmit={e=>{e.preventDefault();connect()}}><label className="block text-xs text-neutral-500">{__('Automation API token')}<Input type="password" value={token} onChange={e=>setToken(e.target.value)} autoComplete="off"/></label><Button type="submit" variant="primary">{__('Connect')}</Button></form>{error&&<p role="alert" className="text-sm text-red-400">{error}</p>}</main>;
 return <BrowserRouter basename={(window as any).automationFrappe?'/automations':undefined}>{error&&<div role="alert" className="fixed bottom-4 left-4 right-4 z-[10001] flex w-fit max-w-lg items-center gap-3 rounded-lg border border-edge bg-panel py-2.5 pl-4 pr-2.5 text-sm text-red-400 shadow-xl">{error}<Button onClick={()=>setError('')}>{__('Dismiss')}</Button></div>}<Routes><Route path="/app/workflows" element={<Workflows/>}/><Route path="/app/workflows/describe" element={<DescribePage/>}/><Route path="/app/workflows/new" element={<WorkflowBuilderPage mode="new"/>}/><Route path="/app/workflows/:workflowId" element={<WorkflowBuilderPage mode="detail"/>}/><Route path="*" element={<Navigate to="/app/workflows" replace/>}/></Routes></BrowserRouter>
}
loadTranslations().finally(()=>createRoot(document.getElementById('root')!).render(<><Appearance/><PageGuard><App/></PageGuard></>));
