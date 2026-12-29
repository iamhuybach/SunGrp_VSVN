# GET /api/v1/pois/{poi_id}/practical_info

## Tổng quan

| Mục | Giá trị |
|---|---|
| Description | Thông tin thực tế của một POI còn `apps.srv_poi_info.deleted_at` null. Không có dòng thì HTTP 404. `data.id` là id trên path. `data.poi_id` là `apps.srv_poi_info.poi_id` sau resolve. Id path là `apps.srv_poi_legacy_id_map.legacy_poi_id` thì sáu trường `apps.srv_poi_multi_lang` (`description`, `time_to_spend`, `cost`, `best_time`, `business_sector_label`, `business_category_label`) đọc theo `apps.srv_poi_legacy_id_map.lang`. Id path đã là `apps.srv_poi_info.poi_id` thì sáu trường đó theo query `lang`, rồi `Accept-Language`, rồi `vi`. Thiếu dòng đúng lang thì từng trường lấy `vi`. `holiday_exceptions` ghi nguyên text khi đó là đúng một giá trị JSON, còn JSON hỏng thì null. |
| Method | GET |
| Endpoint | /api/v1/pois/{poi_id}/practical_info |

## Request header

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | Accept-Language | string | không | Dùng khi không có query `lang`. Thiếu cả hai thì `vi`. |
| 2 | X-Request-Id | string | không | Ghi vào `meta.trace_id`. |
| 3 | Authorization | string | có | `Bearer <token>`. Token khớp biến môi trường `POI_API_BEARER_TOKEN` của server. Thiếu header, scheme khác `Bearer`, hoặc token sai trả HTTP 401. |

## Request param

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | poi_id | string | có | path. Nhận `apps.srv_poi_info.poi_id` hoặc `apps.srv_poi_legacy_id_map.legacy_poi_id` khi `poi_id_status` là `OK`. `data.id` là đúng id trên path. `data.poi_id` là `apps.srv_poi_info.poi_id` đã resolve. |
| 2 | lang | string | không | query. Id path là legacy thì sáu field `apps.srv_poi_multi_lang` dùng `apps.srv_poi_legacy_id_map.lang`, không dùng query này. |

## Response

| Stt | Field | Type | Required | Source Field | Description |
|---|---|---|---|---|---|
| 1 | success | boolean | có | envelope | `true` khi HTTP 200. |
| 2 | code | integer | có | envelope | Thành công là `200`. |
| 3 | message | string | có | envelope | `POI practical info retrieved successfully`. |
| 4 | data | object | có | envelope | |
| 5 | data.id | string | có | path poi_id | Đúng chuỗi client gửi trên path. |
| 5a | data.poi_id | string | có | apps.srv_poi_info.poi_id | `poi_id` sau resolve. |
| 6 | data.name | string | có | apps.srv_poi_info.poi_name | |
| 7 | data.description | string | có | apps.srv_poi_multi_lang.description | |
| 8 | data.time_to_spend | object | có | apps.srv_poi_multi_lang.time_to_spend | Một key text thành `{label, value}`. Đúng hai key `text` và `label`, cả hai là text, thành `{label, value=text}`. Shape khác thì null. |
| 9 | data.cost | object | có | apps.srv_poi_multi_lang.cost | Cùng quy tắc `time_to_spend`. |
| 10 | data.best_time | object | có | apps.srv_poi_multi_lang.best_time | Cùng quy tắc `time_to_spend`. |
| 11 | data.cover | object | có | apps.srv_poi_info.cover_file_id/cover_id/cover_cdn_url/cover_blur_hash/cover_width_px/cover_height_px/cover_mime_type; fallback apps.srv_poi_media_gallery.file_id/media_id/cdn_url/blur_hash/width_px/height_px/mime_type | Ưu tiên `srv_poi_info` khi `cover_cdn_url` khác rỗng, ngược lại fallback gallery (`is_cover` true, `is_active` null/true, `deleted_at` null, `cdn_url` khác rỗng; `display_order ASC NULLS LAST, media_id ASC`). Không có thì null. |
| 12 | data.ratings | object | có | apps.srv_poi_info.source_name; apps.srv_poi_info.rating_overall; apps.srv_poi_info.rating_count | Luôn là object. |
| 13 | data.business_tags | object | có | apps.srv_poi_info.business_sector/business_category; apps.srv_poi_multi_lang.business_sector_label/business_category_label | Mã trả nguyên cột; bổ sung `business_sector_label`, `business_category_label` theo ngôn ngữ hiệu lực rồi `vi` (thiếu thì null). |
| 14 | data.status | object | có | apps.srv_poi_info.operating_status; apps.srv_poi_info.is_verified; apps.srv_poi_info.is_recommended; apps.srv_poi_info.is_bookable | |
| 14a | data.booking | object | có | apps.srv_poi_info.booking_status; apps.srv_poi_info.booking_method; apps.srv_poi_info.booking_url | Luôn là object `{booking_status, booking_method, booking_url}`. Nguồn partner passthrough từ `business_services`; nguồn google/khác là null. |
| 14b | data.booking.booking_status | string | có | apps.srv_poi_info.booking_status | Trạng thái đặt chỗ partner; google/khác là null. |
| 14c | data.booking.booking_method | string | có | apps.srv_poi_info.booking_method | Phương thức đặt chỗ partner; google/khác là null. |
| 14d | data.booking.booking_url | string | có | apps.srv_poi_info.booking_url | URL đặt chỗ partner; google/khác là null. |
| 15 | data.operating_hours | object | có | apps.srv_poi_info.operating_hours | `{value: [...]}` hoặc null khi cột null. |
| 16 | data.holiday_exceptions | json | có | apps.srv_poi_info.holiday_exceptions | Đúng một giá trị JSON thì ghi nguyên text cột. JSON hỏng hoặc có token thừa thì null. Không đổi khóa bên trong. |
| 17 | data.address | object | có | apps.srv_poi_info.full_address; apps.srv_poi_info.city; apps.srv_poi_info.district | |
| 18 | data.geo_location | object | có | apps.srv_poi_info.lat; apps.srv_poi_info.lng | |
| 19 | data.destinations | object | có | apps.srv_poi_info.destination_id; apps.srv_poi_info.destination_portal_id; apps.srv_poi_info.destination_name | Luôn `{id, portal_id, name}`. Ba mảng được parse độc lập, là mảng chuỗi JSON hoặc null (D-1 task 20261126-destinations-json-array; D-01 task 20261224-add-destination-portal-id-api); API không đảm bảo độ dài hay chỉ số khớp nhau giữa ba mảng. |
| 19a | data.destinations.id | array<string> | có | apps.srv_poi_info.destination_id | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. |
| 19b | data.destinations.portal_id | array<string> | có | apps.srv_poi_info.destination_portal_id | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. Có thể `null` trong khi `id` có dữ liệu đối với POI `LEGACY_INIT` (D-03). |
| 19c | data.destinations.name | array<string> | có | apps.srv_poi_info.destination_name | Parse mảng JSON trong text. Null/rỗng/không phải mảng/phần tử không phải chuỗi → null. Không bịa phần tử, không bỏ `\`. |
| 20 | data.phone | string | có | apps.srv_poi_info.phone | Không ghi log. |
| 21 | data.email | string | có | apps.srv_poi_info.email | Không ghi log. |
| 22 | data.website_url | string | có | apps.srv_poi_info.website_url | Không ghi log. |
| 23 | meta | object | có | envelope | Không có `meta.pagination`. |
| 24 | meta.timestamp | string | có | envelope | |
| 25 | meta.trace_id | string | có | envelope | |
| 26 | errors | array | có | envelope | Null khi thành công. |

## Status code

| HTTP | Code | Description |
|---|---|---|
| 200 | null | POI còn hiệu lực. |
| 401 | ERR_UNAUTHORIZED | Thiếu `Authorization`, scheme khác `Bearer`, token sai, hoặc server chưa cấu hình token. Kiểm tra trước mọi mã khác. Message `Missing or invalid bearer token.` Header `WWW-Authenticate: Bearer`. |
| 404 | POI_NOT_FOUND | Không có `apps.srv_poi_info.poi_id` với `deleted_at` null. |
| 500 | INTERNAL_SERVER_ERROR | Lỗi không phân loại. JSON hỏng ở một trường chỉ làm trường đó null hoặc mảng rỗng. |

## Sample request

```http
GET /api/v1/pois/14b2e2c4-95a8-d851-240f-c25e4e8cdb7a/practical_info?lang=vi HTTP/1.1
Authorization: Bearer <token>
X-Request-Id: 22222222-2222-2222-2222-222222222222
```

## Sample response

Lấy từ Dev ngày 2026-11-11. `phone` và `email` có giá trị trên Dev và được để `null` trong file này. Task `20261201-practical-info-echo-input-id` thêm `poi_id` bằng đúng giá trị `id` đã ghi. Không phải bản chụp Dev mới.

```json
{
  "success": true,
  "code": 200,
  "message": "POI practical info retrieved successfully",
  "data": {
    "id": "14b2e2c4-95a8-d851-240f-c25e4e8cdb7a",
    "poi_id": "14b2e2c4-95a8-d851-240f-c25e4e8cdb7a",
    "name": "French Village Ba Na Hills Viewpoint",
    "description": "French Village Ba Na Hills Viewpoint là điểm ngắm cảnh lý tưởng với kiến trúc châu Âu cổ kính mang đến trải nghiệm như lạc bước giữa lòng nước Pháp trên đỉnh núi Bà Nà",
    "time_to_spend": null,
    "cost": null,
    "best_time": null,
    "cover": {
      "id": "650745105623310604",
      "media_id": "743d1739d195cf9a6bb428dd1c411a3cac900b958bed055bdc713f8dfe2c990e",
      "cdn_url": "https://cdn.example.com/pois/cover.jpg",
      "blur_hash": "LEHV6nWB2yk8pyo0adR*.7kCMdnj",
      "width_px": 1200,
      "height_px": 800,
      "mime_type": "image/jpeg"
    },
    "ratings": {
      "source": "partner",
      "ratings_count": null,
      "ratings_avg_score": null
    },
    "business_tags": {
      "business_sector": "attraction",
      "business_category": null,
      "business_sector_label": "Tham quan",
      "business_category_label": null
    },
    "status": {
      "operating_status": "",
      "is_verified": null,
      "is_recommended": true,
      "is_bookable": null
    },
    "booking": {
      "booking_status": null,
      "booking_method": null,
      "booking_url": null
    },
    "operating_hours": {
      "value": [
        {
          "day_of_week": 1,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 2,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 3,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 4,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 5,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 6,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        },
        {
          "day_of_week": 7,
          "open_time": "08:00",
          "close_time": "22:00",
          "is_open_all_day": false,
          "is_closed": false
        }
      ]
    },
    "holiday_exceptions": [
      {
        "date": "30/07/2026",
        "hours": [
          {
            "open_time": "08:00",
            "close_time": "12:00"
          }
        ],
        "title": "Quốc Khánh",
        "status": true
      }
    ],
    "address": {
      "full_address": "00, Hòa Ninh, Xã Bà Nà, Thành phố Đà Nẵng",
      "street": "Hòa Ninh",
      "ward": "Xã Bà Nà",
      "district": null,
      "city": "Thành phố Đà Nẵng",
      "country_code": null
    },
    "geo_location": null,
    "phone": null,
    "email": null,
    "website_url": "https://partner-portal.visitvietnam.asia/",
    "destinations": {
      "id": null,
      "portal_id": null,
      "name": null
    }
  },
  "meta": {
    "timestamp": "2026-11-11T06:59:23.581325900Z",
    "trace_id": "22222222-2222-2222-2222-222222222222"
  },
  "errors": null
}
```

Ví dụ minh hoạ (không phải bản chụp Dev): `"destinations": {"id": ["dest_01"], "portal_id": ["portal_01"], "name": ["Hà Nội"]}`.
