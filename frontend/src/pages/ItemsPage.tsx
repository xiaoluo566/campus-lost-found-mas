import { useState, type FormEvent } from 'react'
import type { CampusZoneDTO, ImageUploadDTO, ItemDeletedDTO, ItemPageDTO, ItemPublicDTO, ItemStatus, ItemType, UserDTO } from '../api/types'
import { ApiFeedback, formatDateTime, useApiAction, useResource } from '../components/apiState'
import ItemForm, { categoryLabel, CategoryOptions, itemTypeLabel, ZoneOptions, type ItemDraft } from '../components/ItemForm'

const PAGE_SIZE = 20
const statusLabel: Record<ItemStatus, string> = { open: '待处理', negotiating: '协商中', matched: '已匹配', closed: '已关闭' }
const filterFields = ['keyword', 'item_type', 'category', 'campus_zone', 'status'] as const

function imageSource(value: string | null) {
  if (!value) return undefined
  try {
    const url = new URL(value, window.location.origin)
    return url.origin === window.location.origin ? url.href : undefined
  } catch {
    return undefined
  }
}

export default function ItemsPage({ token, user, zones, onExpired, onLogin }: {
  token?: string; user?: UserDTO; zones: CampusZoneDTO[]; onExpired: (message: string) => void; onLogin: () => void
}) {
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<number>()
  const [form, setForm] = useState<'create' | 'edit'>()
  const [confirmClose, setConfirmClose] = useState(false)
  const [notice, setNotice] = useState('')
  const [uploadError, setUploadError] = useState('')
  const list = useResource<ItemPageDTO>(`/items?page=${page}&page_size=${PAGE_SIZE}${filter ? `&${filter}` : ''}`)
  const detail = useResource<ItemPublicDTO>(selected === undefined ? null : `/items/${selected}`)
  const action = useApiAction(token, onExpired)
  const item = detail.data
  const owned = Boolean(item && item.owner_id === user?.id)
  const editable = owned && item?.status === 'open'
  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / (list.data?.page_size || PAGE_SIZE)))
  const zoneName = (code: string) => zones.find(zone => zone.code === code)?.name ?? code

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const next = new URLSearchParams()
    for (const key of filterFields) {
      const value = String(fields.get(key) ?? '').trim()
      if (value) next.set(key, value)
    }
    const query = next.toString()
    if (query === filter && page === 1) list.refresh()
    else { setFilter(query); setPage(1) }
  }

  function clearFeedback() {
    action.clearError()
    setNotice('')
    setUploadError('')
    setConfirmClose(false)
  }

  function openDetail(id?: number) {
    clearFeedback()
    setForm(undefined)
    setSelected(id)
  }

  async function save(type: ItemType, draft: ItemDraft) {
    if (!token) return
    const editing = form === 'edit' && item
    const updated = await action.run<ItemPublicDTO>(editing ? `/items/${item.id}` : '/items', {
      method: editing ? 'PATCH' : 'POST', body: editing ? draft : { ...draft, item_type: type },
    })
    if (updated) {
      setNotice(editing ? '物品已更新。' : '物品已发布，可在详情上传图片。')
      setForm(undefined)
      setSelected(updated.id)
      detail.refresh()
      list.refresh()
    }
  }

  async function closeItem(id: number) {
    const result = await action.run<ItemDeletedDTO>(`/items/${id}`, { method: 'DELETE' })
    if (result) {
      openDetail()
      setNotice(`物品 #${result.deleted_item_id} 已关闭。`)
      list.refresh()
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>, id: number) {
    event.preventDefault()
    const uploadForm = event.currentTarget
    const body = new FormData(uploadForm)
    const file = body.get('file')
    if (!(file instanceof File) || file.size === 0 || file.size > 5 * 1024 * 1024 || !/\.(jpe?g|png|webp)$/i.test(file.name)) {
      setUploadError('请选择不超过 5 MB 的 JPG、PNG 或 WebP 图片。')
      return
    }
    setUploadError('')
    const result = await action.run<ImageUploadDTO>(`/items/${id}/image`, { method: 'POST', body })
    if (result) {
      uploadForm.reset()
      setNotice('图片已上传。')
      detail.refresh()
      list.refresh()
    }
  }

  return <section className="page-stack" aria-label="失物招领">
    <div className="space-row">
      <h2>失物招领</h2>
      <button type="button" className="primary" disabled={action.pending} onClick={() => {
        if (!user) { onLogin(); return }
        openDetail()
        setForm('create')
      }}>{user ? '发布信息' : '登录后发布'}</button>
    </div>
    <ApiFeedback error={action.error} />
    {notice && <p role="status">{notice}</p>}
    {form === 'create' && (zones.length > 0 ? <ItemForm zones={zones} pending={action.pending}
      onSave={(type, draft) => void save(type, draft)} onCancel={() => openDetail()} />
      : <p role="status">发布需要校园地标。请确认后端已连接，再刷新页面。</p>)}
    <form className="form-stack" aria-label="筛选物品" onSubmit={search}>
      <div className="form-grid">
        <label>关键词<input name="keyword" placeholder="搜索物品名称或描述" /></label>
        <label>记录类型<select name="item_type"><option value="">全部类型</option><option value="lost">失物</option><option value="found">招领</option></select></label>
        <label>物品类别<select name="category"><option value="">全部类别</option><CategoryOptions /></select></label>
        <label>发生地点<select name="campus_zone"><option value="">全部地点</option><ZoneOptions zones={zones} /></select></label>
        <label>物品状态<select name="status"><option value="">全部状态</option>
          {Object.entries(statusLabel).map(([value, label]) => <option value={value} key={value}>{label}</option>)}
        </select></label>
      </div>
      <button className="secondary" disabled={list.loading || action.pending}>查询</button>
    </form>
    {selected !== undefined && <section className="studio-section" aria-label="物品详情">
      <div className="space-row"><h3>物品详情 #{selected}</h3>
        <button type="button" disabled={action.pending} onClick={() => openDetail()}>收起详情</button>
      </div>
      <ApiFeedback loading={detail.loading} error={detail.error} onRetry={detail.refresh} />
      {item && (form === 'edit' ? <ItemForm key={item.id} item={item} zones={zones} pending={action.pending}
        onSave={(type, draft) => void save(type, draft)} onCancel={() => { setForm(undefined); clearFeedback() }} /> : <>
        <h4>{item.title} <span className="badge">{statusLabel[item.status]}</span></h4>
        <p>{categoryLabel[item.category]} · {zoneName(item.campus_zone)} · {formatDateTime(item.event_time)}</p>
        <p>{item.public_summary}</p>
        {[item.color, item.brand, ...item.tags].filter(Boolean).length > 0 && <p>{[item.color, item.brand, ...item.tags].filter(Boolean).join(' · ')}</p>}
        {imageSource(item.image_url) && <img className="item-photo" src={imageSource(item.image_url)} alt={`${item.title}实物照片`} loading="lazy" />}
        {editable && <div className="control-row">
          <button type="button" className="secondary" disabled={action.pending} onClick={() => { clearFeedback(); setForm('edit') }}>编辑物品</button>
          <button type="button" disabled={action.pending} onClick={() => { clearFeedback(); setConfirmClose(true) }}>关闭记录</button>
        </div>}
        {editable && confirmClose && <div className="module-notice page-stack">
          <p>关闭后该物品不再参与匹配。确定关闭这条记录吗？</p>
          <div className="control-row">
            <button type="button" className="primary" disabled={action.pending} onClick={() => void closeItem(item.id)}>确认关闭</button>
            <button type="button" disabled={action.pending} onClick={() => setConfirmClose(false)}>取消关闭</button>
          </div>
        </div>}
        {owned && <form className="form-stack" onSubmit={event => void upload(event, item.id)}>
          <label>实物图片（JPG、PNG 或 WebP，最大 5 MB）
            <input type="file" name="file" accept=".jpg,.jpeg,.png,.webp" required disabled={action.pending} />
          </label>
          {uploadError && <p className="error" role="alert">{uploadError}</p>}
          <button className="secondary" disabled={action.pending}>上传图片</button>
        </form>}
      </>)}
    </section>}
    <ApiFeedback loading={list.loading} error={list.error} onRetry={list.refresh} />
    {list.data && <>
      <p>找到 {list.data.total} 条记录。{list.data.items.length === 0 && '当前页没有物品。'}</p>
      <div className="record-list">{list.data.items.map(record => <article className="page-stack" key={record.id}>
        <div className="space-row"><h3>{record.title}</h3><span className="badge">{itemTypeLabel[record.item_type]} · {statusLabel[record.status]}</span></div>
        <p>{record.public_summary}</p>
        <p>{categoryLabel[record.category]} · {zoneName(record.campus_zone)} · {formatDateTime(record.event_time)}</p>
        <button type="button" className="secondary align-start" disabled={action.pending} onClick={() => openDetail(record.id)} aria-label={`查看${record.title}详情`}>查看详情</button>
      </article>)}</div>
      {pages > 1 && <div className="control-row" aria-label="物品分页">
        <button type="button" className="secondary" disabled={page <= 1 || action.pending} onClick={() => setPage(page - 1)}>上一页</button>
        <span>第 {page} / {pages} 页</span>
        <button type="button" className="secondary" disabled={page >= pages || action.pending} onClick={() => setPage(page + 1)}>下一页</button>
      </div>}
    </>}
  </section>
}
