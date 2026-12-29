import {Icon} from '../components/icons';
import {useState,useEffect,useRef} from 'react';
import {__} from '../lib/i18n';
import {Input} from '../components/ui';
import {MappedInput,CodeEditor} from './Editors';
export function ApiRows({label,values,onChange}:{label:string;values:Record<string,any>;onChange:(v:Record<string,any>,error?:string)=>void}){
 const [rows,setRows]=useState(()=>Object.entries(values));const [error,setError]=useState('');const last=useRef(JSON.stringify(values));
 useEffect(()=>{const next=JSON.stringify(values);if(next!==last.current){last.current=next;setRows(Object.entries(values));setError('')}},[values]);
 const save=(next:Array<[string,any]>)=>{setRows(next);const keys=next.filter(([k,v])=>k||v).map(([k])=>k);const problem=keys.some(k=>!k.trim())?__('Enter a key for each value.'):new Set(keys).size!==keys.length?__('Each key must be unique.'):'';setError(problem);last.current=JSON.stringify(Object.fromEntries(next.filter(([k])=>k)));onChange(JSON.parse(last.current),problem)};
 return <div className="space-y-3">{rows.map(([key,value],i)=><div key={i} className="grid grid-cols-[minmax(75px,1fr)_minmax(120px,2fr)_28px] items-start gap-2"><Input aria-label={__('{0} key {1}',[label,i+1])} placeholder={__('Key')} value={key} onChange={e=>save(rows.map((r,n)=>n===i?[e.target.value,r[1]]:r))}/><MappedInput label={__('{0} value {1}',[label,i+1])} value={value?.$ref?'{{'+value.$ref+'}}':typeof value==='object'?JSON.stringify(value):String(value??'')} onChange={value=>save(rows.map((r,n)=>n===i?[r[0],value]:r))}/><button type="button" aria-label={__('Remove {0} {1}',[label,i+1])} className="icon-btn -ml-1 mt-0.5 h-8 w-8 hover:bg-red-500/10 hover:text-red-400" onClick={()=>save(rows.filter((_,n)=>n!==i))}><Icon name="trash"/></button></div>)}<button type="button" className="flex items-center gap-1 text-sm font-medium text-accent hover:underline" onClick={()=>setRows([...rows,['','']])} ><Icon name="plus"/>{__('Add another item')}</button>{error&&<p role="alert" className="text-xs text-red-400">{error}</p>}</div>
}
export function ApiBody({config,onChange}:{config:Record<string,any>;onChange:(v:Record<string,any>)=>void}){
 const contentType=config.contentType??'application/json';const json=contentType==='application/json';const value=config.bodyDraft??(json?JSON.stringify(config.body??{},null,2):String(config.body??''));
 if(contentType==='application/x-www-form-urlencoded'&&!config.body?.$ref)return <ApiRows key={contentType} label={__('Form field')} values={config.body??{}} onChange={(body,bodyError)=>onChange({body,bodyError,bodyDraft:undefined})}/>;
 return <><CodeEditor label={__('Raw body')} language={json?'json':contentType==='application/xml'?'html':'text'} value={value} onChange={text=>{if(!json){onChange({body:text,bodyDraft:undefined,bodyError:undefined});return}try{onChange({body:JSON.parse(text),bodyDraft:text,bodyError:undefined})}catch{onChange({bodyDraft:text,bodyError:__('Correct the JSON body before running this action.')})}}}/>{config.bodyError&&<p role="alert" className="text-xs text-red-400">{config.bodyError}</p>}</>
}
