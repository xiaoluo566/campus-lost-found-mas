import type { ItemPageDTO } from '../api/types'

// TODO(Member C): GET /items 分页查询，POST /items 发布，POST /items/{item_id}/image 上传 FormData。
export default function ItemsPage({ items }: { items?: ItemPageDTO }) {
  return (
    <>
      <h2>失物招领</h2>
      <p>{items ? `物品总数：${items.total}` : '物品检索、发布和图片上传待接入。'}</p>
    </>
  )
}
