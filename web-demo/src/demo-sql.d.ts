declare module 'sql.js' {
  type Database = {
    run: (query: string, args?: string[]) => void
    exec: (query: string) => { values: string[][] }[]
    export: () => Uint8Array
    close: () => void
  }
  export default function initSqlJs(config: {locateFile: (file: string)=>string}): Promise<{
    Database: new (data?:Uint8Array)=>Database
  }>
}
declare module '*?url' {
  const url: string
  export default url
}
