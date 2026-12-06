export type Citation = { type:string;ref_id:string;label:string;page?:number;passage?:string;sql?:string;columns?:string[];rows?:unknown[][] }
export type Step = {agent:string;action:string;latency_ms:number;tokens:number;cost:number}
export type Answer = {conversation_id:string;answer:string;citations:Citation[];steps:Step[];notes:string[]}
export async function request(path:string,key:string,options:RequestInit={}) {
  const response=await fetch('/api/'+path,{...options,headers:{'X-API-Key':key,...options.headers}})
  if(!response.ok) throw Error((await response.json().catch(()=>null))?.error?.message || response.statusText)
  return response
}
export async function chat(key:string,question:string,conversation_id:string|undefined,event:(name:string,data:any)=>void) {
  const response=await request('chat',key,{method:'POST',headers:{Accept:'text/event-stream','Content-Type':'application/json'},body:JSON.stringify({question,conversation_id})})
  const reader=response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer='', finished=false
  while(true){
    const {done,value}=await reader.read()
    if(done) break
    buffer+=value
    let cut
    while((cut=buffer.indexOf('\n\n'))>=0){
      const lines=buffer.slice(0,cut).split('\n')
      buffer=buffer.slice(cut+2)
      const name=lines[0].slice(7),data=JSON.parse(lines[1].slice(6))
      if(name==='error') throw Error(data.message)
      event(name,data)
      if(name==='final') finished=true
    }
  }
  if(!finished) throw Error('The connection closed before the answer arrived.')
}
