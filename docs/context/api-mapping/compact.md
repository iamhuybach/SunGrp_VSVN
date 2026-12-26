# POST /api/v1/pois/compact

## Tổng quan

| Mục | Giá trị |
|---|---|
| Description | Truy vấn POI rút gọn theo danh sách `poi_id`. Thứ tự `apps.srv_poi_info.created_at` giảm dần, rồi `apps.srv_poi_info.poi_id` tăng dần. Chỉ dòng `apps.srv_poi_info.deleted_at` null. Ảnh bìa lấy từ `apps.srv_poi_info` khi `cover_cdn_url` khác rỗng, ngược lại fallback sang `apps.srv_poi_media_gallery` (chỉ ảnh `is_cover = true`, `is_active` null/true, `deleted_at` null, `cdn_url` khác rỗng; ưu tiên `display_order ASC NULLS LAST, media_id ASC`). |
| Method | POST |
| Endpoint | /api/v1/pois/compact |

## Request header

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | Content-Type | string | không | Phải là `application/json`. Sai kiểu trả HTTP 415. |
| 2 | Accept-Language | string | không | Dùng khi body không có `lang`. Thiếu cả hai thì `vi`. |
| 3 | X-Request-Id | string | không | Ghi vào `meta.trace_id`. Thiếu thì server tạo UUID. |
| 4 | Authorization | string | có | `Bearer <token>`. Token khớp biến môi trường `POI_API_BEARER_TOKEN` của server. Thiếu header, scheme khác `Bearer`, hoặc token sai trả HTTP 401. |

## Request param

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | không có | không có | không | Không có path hay query. `GET /api/v1/pois/compact` trả HTTP 405. |

## Request body

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | lang | string | không | Ngôn ngữ mô tả. Thiếu thì dùng `Accept-Language`, rồi `vi`. |
| 2 | ids | array | không | Nhận `apps.srv_poi_info.poi_id` hoặc `apps.srv_poi_legacy_id_map.legacy_poi_id` (`poi_id_status` = `OK`). `data.id` là `poi_id` mới. Tối thiểu 1, tối đa 20 phần tử. Mỗi phần tử không rỗng, dài tối đa 128. Thiếu, rỗng, quá 20, hoặc phần tử blank trả HTTP 422. |

## Response

| Stt | Field | Type | Required | Source Field | Description |
|---|---|---|---|---|---|
| 1 | success | boolean | có | envelope | `true` khi HTTP 200. |
| 2 | code | integer | có | envelope | Thành công là `200`. |
| 3 | message | string | có | envelope | `Compact POIs retrieved successfully`. |
| 4 | data | array | có | envelope | Danh sách POI. Id không có trong bảng thì vắng khỏi mảng. |
| 5 | data[].id | string | có | apps.srv_poi_info.poi_id | |
| 6 | data[].name | string | có | apps.srv_poi_info.poi_name | |
| 7 | data[].description | string | có | apps.srv_poi_multi_lang.description | Chuỗi không rỗng đầu tiên theo ngôn ngữ đã resolve rồi `vi`. Không có thì null. |
| 8 | data[].cover | object | có | apps.srv_poi_info.cover_file_id/cover_id/cover_cdn_url/cover_blur_hash/cover_width_px/cover_height_px/cover_mime_type; fallback apps.srv_poi_media_gallery.file_id/media_id/cdn_url/blur_hash/width_px/height_px/mime_type | Ưu tiên `srv_poi_info` khi `cover_cdn_url` khác rỗng (không xét `cover_id`/`cover_blob_url`), ngược lại lấy từ gallery có `cdn_url` khác rỗng. Không có nguồn nào hợp lệ thì null. Không trộn field giữa hai bảng. |
| 9 | data[].cover.id | string | có | apps.srv_poi_info.cover_file_id hoặc apps.srv_poi_media_gallery.file_id | Có thể null nếu chưa có `file_id`. |
| 10 | data[].cover.media_id | string | có | apps.srv_poi_info.cover_id hoặc apps.srv_poi_media_gallery.media_id | |
| 10a | data[].cover.cdn_url | string | có | apps.srv_poi_info.cover_cdn_url hoặc apps.srv_poi_media_gallery.cdn_url | Luôn khác rỗng khi `cover` khác null. |
| 10b | data[].cover.blur_hash | string | có | apps.srv_poi_info.cover_blur_hash hoặc apps.srv_poi_media_gallery.blur_hash | Có thể null. |
| 10c | data[].cover.width_px | integer | có | apps.srv_poi_info.cover_width_px hoặc apps.srv_poi_media_gallery.width_px | Có thể null. |
| 10d | data[].cover.height_px | integer | có | apps.srv_poi_info.cover_height_px hoặc apps.srv_poi_media_gallery.height_px | Có thể null. |
| 10e | data[].cover.mime_type | string | có | apps.srv_poi_info.cover_mime_type hoặc apps.srv_poi_media_gallery.mime_type | Có thể null. |
| 11 | data[].rating | object | có | apps.srv_poi_info.rating_overall; apps.srv_poi_info.rating_count | Null khi cả hai null. |
| 12 | data[].rating.ratings_avg_score | number | có | apps.srv_poi_info.rating_overall | |
| 13 | data[].rating.ratings_count | integer | có | apps.srv_poi_info.rating_count | |
| 14 | data[].business_tags | object | có | apps.srv_poi_info.business_sector/business_category/subcategory_tags; apps.srv_poi_multi_lang.business_sector_label/business_category_label | Null khi cả `business_sector` và `business_category` null. Mã trả nguyên cột; nhãn `business_sector_label`, `business_category_label` lấy theo `lang` rồi `vi`, thiếu thì null. |
| 15 | data[].address | object | có | apps.srv_poi_info.full_address; apps.srv_poi_info.city; apps.srv_poi_info.district | Null khi cả ba null hoặc rỗng. |
| 16 | data[].geo_location | object | có | apps.srv_poi_info.lat; apps.srv_poi_info.lng | Null khi thiếu một trong hai. |
| 17 | data[].destinations | object | có | apps.srv_poi_info.destination_id; apps.srv_poi_info.destination_portal_id; apps.srv_poi_info.destination_name | Luôn `{id, portal_id, name}`. Ba mảng được parse độc lập, là mảng chuỗi JSON hoặc null (D-1 task 20261126-destinations-json-array; D-01 task 20261224-add-destination-portal-id-api); API không đảm bảo độ dài hay chỉ số khớp nhau giữa ba mảng. |
| 17a | data[].destinations.id | array<string> | có | apps.srv_poi_info.destination_id | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. |
| 17b | data[].destinations.portal_id | array<string> | có | apps.srv_poi_info.destination_portal_id | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. Có thể `null` trong khi `id` có dữ liệu đối với POI `LEGACY_INIT` (D-03). |
| 17c | data[].destinations.name | array<string> | có | apps.srv_poi_info.destination_name | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. |
| 18 | meta | object | có | envelope | Không có `meta.pagination`. |
| 19 | meta.timestamp | string | có | envelope | ISO-8601 UTC. |
| 20 | meta.trace_id | string | có | envelope | |
| 21 | errors | array | có | envelope | Null khi thành công. |

## Status code

| HTTP | Code | Description |
|---|---|---|
| 200 | null | Truy vấn thành công. |
| 400 | ERR_BAD_REQUEST | Body JSON hỏng hoặc thiếu. Message cố định `Malformed or missing request body.` Không echo nội dung body. |
| 401 | ERR_UNAUTHORIZED | Thiếu `Authorization`, scheme khác `Bearer`, token sai, hoặc server chưa cấu hình token. Kiểm tra trước mọi mã khác. Message `Missing or invalid bearer token.` Header `WWW-Authenticate: Bearer`. |
| 405 | không có | `GET /api/v1/pois/compact` không có mapping. |
| 415 | không có | Content-Type không phải JSON. |
| 422 | ERR_VALIDATION_FAILED | `ids` thiếu, rỗng, quá 20, hoặc phần tử blank. |
| 500 | INTERNAL_SERVER_ERROR | Lỗi không phân loại. |

## Sample request

```http
POST /api/v1/pois/compact HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Accept-Language: vi
X-Request-Id: 22222222-2222-2222-2222-222222222222

{"lang":"vi","ids":["14b2e2c4-95a8-d851-240f-c25e4e8cdb7a"]}
```

## Sample response

Lấy từ Dev ngày 2026-11-11. Task `20261224-add-destination-portal-id-api` bổ sung `"portal_id": null` trong `destinations` (không phải bản chụp Dev mới).

```json
{
  "success": true,
  "code": 200,
  "message": "Compact POIs retrieved successfully",
  "data": [
    {
      "id": "14b2e2c4-95a8-d851-240f-c25e4e8cdb7a",
      "name": "French Village Ba Na Hills Viewpoint",
      "description": "French Village Ba Na Hills Viewpoint là điểm ngắm cảnh lý tưởng với kiến trúc châu Âu cổ kính mang đến trải nghiệm như lạc bước giữa lòng nước Pháp trên đỉnh núi Bà Nà",
      "cover": {
        "id": "650745105623310604",
        "media_id": "743d1739d195cf9a6bb428dd1c411a3cac900b958bed055bdc713f8dfe2c990e",
        "cdn_url": "https://cdn.example.com/pois/cover.jpg",
        "blur_hash": "LEHV6nWB2yk8pyo0adR*.7kCMdnj",
        "width_px": 1200,
        "height_px": 800,
        "mime_type": "image/jpeg"
      },
      "rating": null,
      "business_tags": {
        "business_sector": "attraction",
        "business_category": null,
        "subcategory_tags": null,
        "business_sector_label": "Tham quan",
        "business_category_label": null
      },
      "address": {
        "full_address": "00, Hòa Ninh, Xã Bà Nà, Thành phố Đà Nẵng",
        "street": "Hòa Ninh",
        "ward": "Xã Bà Nà",
        "district": null,
        "city": "Thành phố Đà Nẵng",
        "country_code": null
      },
      "geo_location": null,
      "destinations": {
        "id": null,
        "portal_id": null,
        "name": null
      }
    }
  ],
  "meta": {
    "timestamp": "2026-11-11T06:59:22.652473500Z",
    "trace_id": "22222222-2222-2222-2222-222222222222"
  },
  "errors": null
}
```

Ví dụ minh hoạ (không phải bản chụp Dev): `"destinations": {"id": ["dest_01"], "portal_id": ["portal_01"], "name": ["Hà Nội"]}`.
