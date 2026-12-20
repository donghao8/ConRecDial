// Both sources return the same public records. The hosted site only reads static files.
async function readJSON(path) {
  const response=await fetch(new URL(path,import.meta.url))
  if(!response.ok)throw Error('Could not open the replay data.')
  return response.json()
}

function expand({fields,rows}) {
  return rows.map(row=>Object.fromEntries(fields.map((key,i)=>[key,row[i]])))
}

export function createSource(hosted,fetchJSON=readJSON) {
  if(!hosted)return {
    listCases:()=>fetchJSON('./api/cases'),
    readCase:id=>fetchJSON('./api/cases/'+encodeURIComponent(id))
  }

  let index,movies,current
  async function listCases() {
    if(!index)index=await fetchJSON('./data/library.json')
    return expand(index.cases)
  }
  async function readCase(id) {
    if(!/^v26_[0-9]{5}$/.test(id))throw Error('Invalid record number.')
    if(!index)await listCases()
    if(index.examples[id])return index.examples[id]
    const part=Math.floor((Number(id.slice(4))-1)/index.size)
    // Keep at most one group of transcripts and the shared movie dictionary.
    // Failed requests remain retryable on an interrupted connection.
    const [cards,group]=await Promise.all([
      movies||fetchJSON('./data/movies.json').then(expand),
      current?.[id]?current:fetchJSON('./data/cases-'+part+'.json')
    ])
    movies=cards
    current=group
    const record=group[id]
    if(!record)throw Error('Record unavailable.')
    const candidates=record.candidates.map((n,i)=>{
      const label=String(i+1).padStart(3,'0')
      if(!cards[n])throw Error('Missing movie card.')
      return {...cards[n],position:i+1,id:'M'+label,work:'M'+label,edition:'E'+label}
    })
    return {...record,candidates}
  }
  return {listCases,readCase}
}

export const {listCases,readCase}=createSource(
  typeof document!=='undefined' && document.documentElement.dataset.replay==='static'
)
