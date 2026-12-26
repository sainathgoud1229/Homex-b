import { useCallback, useEffect, useState } from 'react'
import { getHistory, getResultUrl, getVideoJob, loadReviews, type HistoryRun } from '../services/videoApi'
import { overviewRows, pendingCounts } from '../services/dashboard'

async function pending(row:HistoryRun, signal:AbortSignal) {
  if (!row.job_id) throw new Error()
  const job = await getVideoJob(row.job_id)
  if (job.session_id !== row.session_id) throw new Error()
  if (!job.result_urls?.movement) {
    if (job.metrics?.track_count !== undefined) throw new Error()
    return {standard:0, experimental:0}
  }
  const [response, saved] = await Promise.all([
    fetch(getResultUrl(job.result_urls.movement), {signal}), loadReviews(row.session_id),
  ])
  if (!response.ok) throw new Error()
  return pendingCounts(row.session_id, await response.json(), saved.notes)
}

export default function useOverview(refresh:boolean) {
  const [rows,setRows] = useState<HistoryRun[] | null>(null)
  const [status,setStatus] = useState('Checking')
  const [review,setReview] = useState('—')
  const [revision,setRevision] = useState(0)
  const [camera,setCamera] = useState('Unknown')
  const reload = useCallback(() => {
    setStatus('Checking')
    setRows(null)
    setReview('—')
    setRevision(v => v+1)
  }, [])
  useEffect(() => {
    if (!refresh) return
    window.addEventListener('focus',reload)
    return () => window.removeEventListener('focus',reload)
  },[refresh, reload])
  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal
    const timer = window.setTimeout(() => {
      controller.abort()
      setStatus(old => old === 'Checking' ? 'Timeout' : old)
    },12000)
    navigator.permissions?.query({name:'camera' as PermissionName}).then(r => {
      if (!signal.aborted) setCamera(r.state === 'prompt' ? 'Ask first' : r.state === 'granted' ? 'Allowed' : 'Blocked')
    }).catch(() => {})
    async function read() {
      const history = await getHistory()
      if (signal.aborted) return
      const {replays} = overviewRows(history)
      setRows(history)
      setStatus('Connected')
      const sample = replays.slice(0,5)
      if (!sample.length) return
      const results = await Promise.allSettled(sample.map(row => pending(row, signal)))
      if (signal.aborted || results.some(r => r.status === 'rejected')) return
      let total = 0
      for (const result of results) {
        if (result.status === 'fulfilled') total += result.value.standard + result.value.experimental
      }
      setReview(String(total))
    }
    read().catch(() => { if (!signal.aborted) setStatus('Unavailable') })
      .finally(() => window.clearTimeout(timer))
    return () => { controller.abort(); window.clearTimeout(timer) }
  },[revision])
  return { ...overviewRows(rows ?? []), status, review, camera, reload, ready:rows !== null }
}
