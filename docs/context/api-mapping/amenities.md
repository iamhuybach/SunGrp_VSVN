# GET /api/v1/pois/{poi_id}/amenities

## Tổng quan

| Mục | Giá trị |
|---|---|
| Description | Truy vấn tiện ích của một POI theo nhóm (D-13). Chỉ dòng `apps.srv_poi_amenity.deleted_at` null. Mỗi `(amenity_group, amenity)` trả đúng 1 item; chọn nhãn theo chuỗi ngôn ngữ `lang` yêu cầu → `vi` → `en` → `lang` nhỏ nhất theo thứ tự từ điển. Nhóm và item sắp theo mã tăng dần. Không kiểm tra `apps.srv_poi_info`. |
| Method | GET |
| Endpoint | /api/v1/pois/{poi_id}/amenities |

## Request header

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | X-Request-Id | string | không | `RequestIdFilter` đọc header này, hoặc `X-Request-ID`, ghi vào `meta.trace_id`. Thiếu thì server tạo UUID. |
| 2 | Accept-Language | string | không | Dùng khi không có query `lang`. Thiếu cả hai thì `vi`. |
| 3 | Authorization | string | có | `Bearer <token>`. Token khớp biến môi trường `POI_API_BEARER_TOKEN` của server. Thiếu header, scheme khác `Bearer`, hoặc token sai trả HTTP 401. |

## Request param

| Stt | Field | Type | Required | Description |
|---|---|---|---|---|
| 1 | poi_id | string | có | path. Nhận `apps.srv_poi_info.poi_id` hoặc `apps.srv_poi_legacy_id_map.legacy_poi_id` (`poi_id_status` = `OK`), rồi đọc `apps.srv_poi_amenity.poi_id` bằng `poi_id` mới. |
| 2 | lang | string | không | query. Ngôn ngữ nhãn ưu tiên (`vi`, `en`, `ko`, ...). Ưu tiên hơn `Accept-Language`; thiếu cả hai thì `vi`. |

## Response

| Stt | Field | Type | Required | Source Field | Description |
|---|---|---|---|---|---|
| 1 | success | boolean | có | envelope | `true` khi HTTP 200. |
| 2 | code | integer | có | envelope | Số HTTP trong body. Thành công là `200`. |
| 3 | message | string | có | envelope | Thành công: `POI amenities retrieved successfully`. |
| 4 | data | array | có | envelope | Danh sách `PoiAmenityGroupResponse`. Rỗng khi không còn dòng amenity hợp lệ. |
| 5 | data[].amenity_group | string | có | apps.srv_poi_amenity.amenity_group | Mã nhóm tiện ích (code). |
| 6 | data[].amenity_group_label | string | có | apps.srv_poi_amenity.amenity_group_label | Nhãn nhóm theo chuỗi ngôn ngữ (`lang` → `vi` → `en` → `lang` nhỏ nhất). Thiếu thì null. |
| 7 | data[].items | array | có | không có cột | Mỗi `(amenity_group, amenity)` một phần tử, sắp theo `amenity_code` tăng dần. |
| 8 | data[].items[].amenity_code | string | có | apps.srv_poi_amenity.amenity | Mã tiện ích (code). |
| 9 | data[].items[].amenity_label | string | có | apps.srv_poi_amenity.amenity_label | Nhãn tiện ích theo chuỗi ngôn ngữ. Thiếu thì null (không thay bằng mã). |
| 10 | data[].items[].category_group | string | có | apps.srv_poi_amenity.category_group | Mã nhóm danh mục tiện ích (code). Có thể null. |
| 11 | data[].items[].category_group_label | string | có | apps.srv_poi_amenity.category_group_label | Nhãn nhóm danh mục theo chuỗi ngôn ngữ. Thiếu thì null. |
| 12 | meta | object | có | envelope | |
| 13 | meta.timestamp | string | có | envelope | ISO-8601 UTC. |
| 14 | meta.trace_id | string | có | envelope | Từ `X-Request-Id` hoặc UUID server tạo. |
| 15 | meta.error_code | string | không | envelope | Null khi thành công, key bị bỏ. Khi lỗi là chuỗi ở bảng Status code. |
| 16 | meta.pagination | object | không | envelope | `success` không gắn pagination. Null nên key bị bỏ. |
| 17 | errors | array | có | envelope | Null khi thành công. |
| 18 | errors[].field | string | không | envelope | Có khi HTTP 422. |
| 19 | errors[].code | string | không | envelope | Mã field error hoặc tên constraint, viết hoa. Không phải `meta.error_code`. |
| 20 | errors[].message | string | không | envelope | Message validation. |

## Status code

| HTTP | Code | Description |
|---|---|---|
| 200 | null | Truy vấn thành công. `meta.error_code` null. |
| 400 | ERR_BAD_REQUEST | Handler map `MethodArgumentTypeMismatchException` và `IllegalArgumentException`. `errors` null. |
| 401 | ERR_UNAUTHORIZED | Thiếu `Authorization`, scheme khác `Bearer`, token sai, hoặc server chưa cấu hình token. Kiểm tra trước mọi mã khác. Message `Missing or invalid bearer token.` Header `WWW-Authenticate: Bearer`. |
| 404 | không có | Amenities không trả 404 khi thiếu `srv_poi_info`. |
| 409 | STATE_CONFLICT | Handler map `IllegalStateException`. Message là message của exception. |
| 422 | ERR_VALIDATION_FAILED | Handler map các exception validation. Message `Validation failed`. Method này không gắn `@Min` `@Max`. |
| 500 | INTERNAL_SERVER_ERROR | Handler map `Exception` còn lại. Message `An unexpected error occurred. Please contact support with the trace ID.` |
| 403 | không có | không có trong code |
| 429 | không có | không có trong code |

## Sample request

```http
GET /api/v1/pois/10b414f0-1089-8014-a0a1-612cda96cdc5/amenities HTTP/1.1
Authorization: Bearer <token>
X-Request-Id: 22222222-2222-2222-2222-222222222222
```

## Sample response

Ví dụ minh họa theo contract D-13 (đã bỏ `service_flags`, thêm nhãn đa ngôn ngữ và `category_group`):

```json
{
  "success": true,
  "code": 200,
  "message": "POI amenities retrieved successfully",
  "data": [
    {
      "amenity_group": "accessibility",
      "amenity_group_label": "Tiếp cận",
      "items": [
        {
          "amenity_code": "accessible_parking",
          "amenity_label": "Bãi đỗ xe cho người khuyết tật",
          "category_group": "parking",
          "category_group_label": "Bãi đỗ xe"
        }
      ]
    }
  ],
  "meta": {
    "timestamp": "2026-12-14T07:00:00Z",
    "trace_id": "22222222-2222-2222-2222-222222222222"
  },
  "errors": null
}
```
