# GET /api/v1/pois/{poi_id}/gallery

## Tổng quan

| Mục | Giá trị |
|---|---|
| Description | Ảnh đang hoạt động của một POI. Không kiểm tra POI có trong `apps.srv_poi_info`. POI không có ảnh trả `data` rỗng và `total_items` 0. Sắp `apps.srv_poi_media_gallery.display_order` tăng dần, null cuối, rồi `apps.srv_poi_media_gallery.media_id` tăng dần. |
| Method | GET |
| Endpoint | /api/v1/pois/{poi_id}/gallery |

## Request header

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | X-Request-Id | string | không | Ghi vào `meta.trace_id`. Thiếu thì server tạo UUID. |
| 2 | Authorization | string | có | `Bearer <token>`. Token khớp biến môi trường `POI_API_BEARER_TOKEN` của server. Thiếu header, scheme khác `Bearer`, hoặc token sai trả HTTP 401. |

## Request param

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | poi_id | string | có | path. Nhận `apps.srv_poi_info.poi_id` hoặc `apps.srv_poi_legacy_id_map.legacy_poi_id` (`poi_id_status` = `OK`), rồi lọc `apps.srv_poi_media_gallery.poi_id` bằng `poi_id` mới. `data[].id` là `file_id`, `data[].media_id` là `media_id`. |
| 2 | page | integer | không | query. Mặc định `0`. `@Min(0)`. |
| 3 | size | integer | không | query. Mặc định `20`. `@Min(1)` `@Max(100)`. |

## Response

| Stt | Field | Type | Required | Source Field | Description |
|---|---|---|---|---|---|
| 1 | success | boolean | có | envelope | `true` khi HTTP 200. |
| 2 | code | integer | có | envelope | Thành công là `200`. |
| 3 | message | string | có | envelope | `POI gallery retrieved successfully`. |
| 4 | data | array | có | envelope | Chỉ ảnh `apps.srv_poi_media_gallery.is_active` null/true, `apps.srv_poi_media_gallery.deleted_at` null và `apps.srv_poi_media_gallery.cdn_url` khác null/rỗng. |
| 5 | data[].id | string | có | apps.srv_poi_media_gallery.file_id | Có thể null. |
| 6 | data[].media_id | string | có | apps.srv_poi_media_gallery.media_id | |
| 7 | data[].cdn_url | string | có | apps.srv_poi_media_gallery.cdn_url | Luôn khác rỗng. |
| 8 | data[].blur_hash | string | có | apps.srv_poi_media_gallery.blur_hash | Có thể null. |
| 9 | data[].width_px | integer | có | apps.srv_poi_media_gallery.width_px | Có thể null. |
| 10 | data[].height_px | integer | có | apps.srv_poi_media_gallery.height_px | Có thể null. |
| 11 | data[].mime_type | string | có | apps.srv_poi_media_gallery.mime_type | Có thể null. |
| 12 | data[].display_order | integer | có | apps.srv_poi_media_gallery.display_order | Có thể null. |
| 13 | meta | object | có | envelope | |
| 14 | meta.timestamp | string | có | envelope | ISO-8601 UTC. |
| 15 | meta.trace_id | string | có | envelope | |
| 16 | meta.pagination | object | có | envelope | |
| 17 | meta.pagination.type | string | có | envelope | `offset`. |
| 18 | meta.pagination.page | integer | có | envelope | |
| 19 | meta.pagination.per_page | integer | có | envelope | |
| 20 | meta.pagination.total_items | integer | có | envelope | |
| 21 | meta.pagination.total_pages | integer | có | envelope | |
| 22 | meta.pagination.has_next | boolean | có | envelope | |
| 23 | meta.pagination.has_prev | boolean | có | envelope | |
| 24 | errors | array | có | envelope | Null khi thành công. |

## Status code

| HTTP | Code | Description |
|---|---|---|
| 200 | null | Thành công, kể cả POI không tồn tại. HTTP 404 không xảy ra. |
| 401 | ERR_UNAUTHORIZED | Thiếu `Authorization`, scheme khác `Bearer`, token sai, hoặc server chưa cấu hình token. Kiểm tra trước mọi mã khác. Message `Missing or invalid bearer token.` Header `WWW-Authenticate: Bearer`. |
| 422 | ERR_VALIDATION_FAILED | `page` hoặc `size` ngoài khoảng. |
| 500 | INTERNAL_SERVER_ERROR | Lỗi không phân loại. |

## Sample request

```http
GET /api/v1/pois/a3e34aab-af1d-eed9-9e38-87e5c18265b3/gallery?page=0&size=2 HTTP/1.1
Authorization: Bearer <token>
X-Request-Id: 22222222-2222-2222-2222-222222222222
```

## Sample response

Lấy từ Dev ngày 2026-11-11.

```json
{
  "success": true,
  "code": 200,
  "message": "POI gallery retrieved successfully",
  "data": [
    {
      "id": "650745105623310604",
      "media_id": "00f03cf65bb60964219eabd16e50e79921d32dc5cea2753e5ff4b53e7f2d392d",
      "cdn_url": "https://cdn.example.com/pois/img0.jpg",
      "blur_hash": "LEHV6nWB2yk8pyo0adR*.7kCMdnj",
      "width_px": 1200,
      "height_px": 800,
      "mime_type": "image/jpeg",
      "display_order": 0
    },
    {
      "id": "650745105623310605",
      "media_id": "ece3f8bb8f12d3d5f79e015b8871c95a2b84b4ea5dde07d267b2737d39207f3e",
      "cdn_url": "https://cdn.example.com/pois/img1.jpg",
      "blur_hash": null,
      "width_px": 1024,
      "height_px": 768,
      "mime_type": "image/jpeg",
      "display_order": 1
    }
  ],
  "meta": {
    "timestamp": "2026-11-11T06:59:22.899341200Z",
    "trace_id": "22222222-2222-2222-2222-222222222222",
    "pagination": {
      "type": "offset",
      "page": 0,
      "per_page": 2,
      "total_items": 3,
      "total_pages": 2,
      "has_next": true,
      "has_prev": false
    }
  },
  "errors": null
}
```
