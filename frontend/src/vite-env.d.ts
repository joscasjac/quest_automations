/// <reference types="vite/client" />

// questflows/dialog.js: our modal, in place of the browser's alert, confirm and prompt
type QfDialogOptions={title?:string;message?:string;action?:string;cancel?:string;danger?:boolean;href?:string;newTab?:boolean};
interface Window{qfDialog:{
  alert(options:string|QfDialogOptions,more?:QfDialogOptions):Promise<boolean>;
  confirm(options:string|QfDialogOptions,more?:QfDialogOptions):Promise<boolean>;
  prompt(options:string|QfDialogOptions&{label?:string;value?:string;placeholder?:string;readonly?:boolean},more?:QfDialogOptions):Promise<string|null>;
}}
