# Hướng dẫn kiểm chứng runtime

Trạng thái: `CHỜ CHẠY`

## Phạm vi và môi trường

Máy local. `services/data-serving-service`, `docker compose`. PostgreSQL trên `${POSTGRES_PORT:-55432}`, API trên `8080`. Không chạy lên DEV hay production. Không chạy `ALTER` trên database đã có đủ cột.

## Điều kiện tiên quyết

- Docker đang chạy.
- File `services/data-serving-service/.env` có `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POI_API_BEARER_TOKEN`. Không ghi giá trị vào task.
- DDL repo đã có `apps.srv_poi_legacy_id_map.lang`.

## Baseline trước khi chạy

`GET http://localhost:8080/actuator/health` trả `UP` sau khi compose lên. Schema `apps` có bảng `srv_poi_legacy_id_map` với cột `lang`.

## Các bước thực hiện

Trong `services/data-serving-service`:

1. `docker compose up -d --build`
2. `docker compose exec -T postgres sh -c "psql -U \"$POSTGRES_USER\" -d vv_data_serving -c \"CREATE SCHEMA IF NOT EXISTS apps\""`
3. `docker compose cp ../../sql/postgres/gld_srv_serve.pg.sql postgres:/tmp/gld_srv_serve.pg.sql`
4. `docker compose exec -T postgres sh -c "psql -U \"$POSTGRES_USER\" -d vv_data_serving -v ON_ERROR_STOP=1 -f /tmp/gld_srv_serve.pg.sql"`
5. Chèn dữ liệu tổng hợp, tối đa 50 dòng, không dùng dữ liệu thật:

```sql
INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name) VALUES
  ('poi-new', 'Synthetic Cafe', 'partner');
INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, lang, poi_id, poi_id_status) VALUES
  ('legacy-1', 'vi', 'poi-new', 'OK'),
  ('legacy-2', 'en', 'poi-new', 'OK');
INSERT INTO apps.srv_poi_multi_lang (poi_id, lang, description) VALUES
  ('poi-new', 'vi', 'mo-ta-vi'),
  ('poi-new', 'en', 'mo-ta-en');
```

6. `GET /api/v1/pois/legacy-1/practical_info?lang=en` với `Authorization: Bearer <token>`.
7. `POST /api/v1/pois/practical_info?lang=en` body `{"ids":["legacy-1","legacy-2","poi-new"]}`.
8. `POST /api/v1/pois/practical_info` body `{"poi_name":"Synthetic"}`.

## Kiểm tra kết quả

- GET: HTTP 200, `data.id` = `legacy-1`, `data.poi_id` = `poi-new`, `data.description` = `mo-ta-vi`.
- POST ba id: ba phần tử. `legacy-1` mô tả `mo-ta-vi`, `legacy-2` mô tả `mo-ta-en`, `poi-new` mô tả `mo-ta-en`. Cả ba `poi_id` là `poi-new`.
- POST tên: một phần tử, `id` và `poi_id` đều `poi-new`.
- Dán body đã bỏ token vào `Kết quả người dùng ghi nhận`. Không dán mật khẩu.

## Chạy lại để kiểm tra idempotency

Gọi lại đúng GET ở bước 6. Body `data` giống lần đầu.

## Kiểm tra log và watermark

`docker compose logs data-serving-service` không có token, email, số điện thoại, hay mô tả POI thật. Không có watermark.

## Rollback và forward recovery

- Code: deploy lại image trước. Không drop cột. `data.id` trở lại `poi_id` mới. Client đã đọc `poi_id` phải chịu khi khóa này vắng và bỏ nó khỏi `required_fields`.
- Schema: giữ cột nullable. Không drop.
- `lang` sai hoặc chưa nạp: nạp lại bản copy từ gold. Không cần deploy lại service.
- Xong local: `docker compose down -v`.

## Kết quả người dùng ghi nhận

- Chưa chạy.
