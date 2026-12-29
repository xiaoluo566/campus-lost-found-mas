import { useState, type FormEvent } from 'react'
import type { CampusZoneDTO, ItemCategory, ItemCreateRequest, ItemPublicDTO, ItemType } from '../api/types'

export const categoryLabel: Record<ItemCategory, string> = {
  electronics: '电子设备', card: '证件卡片', keys: '钥匙', book: '书籍资料', bag: '包袋', accessory: '配饰', other: '其他',
}

export const itemTypeLabel: Record<ItemType, string> = { lost: '失物', found: '招领' }
export function CategoryOptions() {
  return Object.entries(categoryLabel).map(([key, label]) => <option value={key} key={key}>{label}</option>)
}

export function ZoneOptions({ zones, current }: { zones: CampusZoneDTO[]; current?: string }) {
  return <>
    {current && !zones.some(zone => zone.code === current) && <option value={current}>{current}</option>}
    {zones.map(zone => <option value={zone.code} key={zone.code}>{zone.name}</option>)}
  </>
}

export type ItemDraft = Omit<ItemCreateRequest, 'item_type' | 'finder_preferences'> & {
  finder_preferences?: NonNullable<ItemCreateRequest['finder_preferences']>
}

function eventTimeInput(value?: string) {
  if (!value) return ''
  const date = new Date(value)
  if (!Number.isFinite(date.getTime())) return ''
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export default function ItemForm({ item, zones, pending, onSave, onCancel }: {
  item?: ItemPublicDTO; zones: CampusZoneDTO[]; pending: boolean
  onSave: (type: ItemType, draft: ItemDraft) => void; onCancel: () => void
}) {
  const [type, setType] = useState<ItemType>(item?.item_type ?? 'lost')
  const [editFeatures, setEditFeatures] = useState(false)
  const [featureCount, setFeatureCount] = useState(0)
  const [error, setError] = useState('')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const text = (name: string) => String(fields.get(name) ?? '').trim()
    const time = new Date(text('event_time'))
    if (!text('title') || !text('public_summary') || !Number.isFinite(time.getTime())) {
      setError('请填写标题、公开描述和有效的发生时间。')
      return
    }
    const draft: ItemDraft = {
      title: text('title'), category: text('category') as ItemCategory,
      campus_zone: text('campus_zone'), event_time: time.toISOString(), public_summary: text('public_summary'),
      color: text('color'), brand: text('brand'), estimated_value: Number(text('estimated_value') || '0'),
      tags: text('tags').split(/[,，]/).map(tag => tag.trim()).filter(Boolean),
    }
    if (type === 'found') {
      draft.finder_preferences = {
        preferred_zones: fields.getAll('preferred_zones').map(String),
        preferred_slots: text('preferred_slots').split(/\r?\n/).map(slot => slot.trim()).filter(Boolean),
      }
      if (!item || editFeatures) {
        const features = Array.from({ length: featureCount }, (_, index) => ({
          feature_key: text(`feature-${index}`), prompt_hint: text(`hint-${index}`), expected_answer: text(`answer-${index}`),
        }))
        if (features.some(feature => !feature.feature_key || !feature.prompt_hint || !feature.expected_answer) ||
          new Set(features.map(feature => feature.feature_key)).size !== features.length) {
          setError('每条核验特征都需填写标识、提示和答案，且标识不可重复。')
          return
        }
        draft.private_features = features
      }
    }
    setError('')
    onSave(type, draft)
  }

  const preferredZones = item?.finder_preferences?.preferred_zones ?? []
  const missingPreferredZones = preferredZones.filter(code => !zones.some(zone => zone.code === code))

  return <form className="form-stack" onSubmit={submit}>
    <fieldset className="form-stack" disabled={pending}>
      <legend>{item ? '编辑物品' : '发布失物或招领'}</legend>
      <div className="form-grid">
        <label>记录类型<select value={type} disabled={Boolean(item)} onChange={event => setType(event.target.value === 'found' ? 'found' : 'lost')}>
          <option value="lost">失物</option><option value="found">招领</option>
        </select></label>
        <label>物品类别<select name="category" required defaultValue={item?.category ?? ''}>
          <option value="">选择类别</option><CategoryOptions />
        </select></label>
        <label>发生地点<select name="campus_zone" required defaultValue={item?.campus_zone ?? ''}>
          <option value="">选择校园地标</option><ZoneOptions zones={zones} current={item?.campus_zone} />
        </select></label>
        <label>发生时间<input name="event_time" type="datetime-local" defaultValue={eventTimeInput(item?.event_time)} required /></label>
      </div>
      <label>物品标题<input name="title" defaultValue={item?.title} required maxLength={120} /></label>
      <label>公开描述<textarea name="public_summary" rows={3} defaultValue={item?.public_summary} required
        placeholder="描述公开特征及丢失或拾得经过。请勿填写核验答案或个人联系方式。" /></label>
      <div className="form-grid">
        <label>颜色<input name="color" maxLength={32} defaultValue={item?.color} /></label>
        <label>品牌<input name="brand" maxLength={64} defaultValue={item?.brand} /></label>
        <label>估值（元）<input name="estimated_value" type="number" min={0} step="0.01" defaultValue={item?.estimated_value} /></label>
        <label>标签（逗号分隔）<input name="tags" defaultValue={item?.tags.join('，')} /></label>
      </div>
      {type === 'found' && <fieldset className="form-stack">
        <legend>交接偏好和核验特征（可选）</legend>
        <label>交接地点（可多选）<select name="preferred_zones" multiple size={Math.min(4, Math.max(2, zones.length))} defaultValue={preferredZones}>
          <ZoneOptions zones={zones} />
          {missingPreferredZones.map(code => <option value={code} key={code}>{code}</option>)}
        </select></label>
        <label>交接时段（每行一个）<textarea name="preferred_slots" rows={2}
          defaultValue={item?.finder_preferences?.preferred_slots.join('\n')} placeholder="工作日 12:30-13:00" /></label>
        {item && <label className="check-label">
          <input type="checkbox" checked={editFeatures} onChange={event => { setEditFeatures(event.target.checked); setFeatureCount(0) }} />
          替换现有核验特征（选中后不填将清空）
        </label>}
        {(!item || editFeatures) && <>
          <p>核验答案不会出现在物品详情中。请勿将答案写入公开描述、标签或图片。</p>
          {Array.from({ length: featureCount }, (_, index) => <div className="form-grid" key={`feature-${index}`}>
            <label>特征标识 {index + 1}<input name={`feature-${index}`} required /></label>
            <label>核验提示 {index + 1}<input name={`hint-${index}`} required /></label>
            <label>正确答案 {index + 1}<input name={`answer-${index}`} type="password" autoComplete="off" required /></label>
          </div>)}
          <div className="control-row">
            <button type="button" className="secondary" disabled={featureCount >= 3} onClick={() => setFeatureCount(count => count + 1)}>添加核验特征</button>
            {featureCount > 0 && <button type="button" onClick={() => setFeatureCount(count => count - 1)}>移除最后一条</button>}
          </div>
        </>}
      </fieldset>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="control-row">
        <button className="primary">{pending ? '保存中…' : item ? '保存修改' : '发布物品'}</button>
        <button type="button" onClick={onCancel}>取消</button>
      </div>
    </fieldset>
  </form>
}
