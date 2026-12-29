-- Patch reconcile Portal DEV/existing DBs: tách business_category khỏi amenity, bỏ 7 amenity_group, thêm 9 amenity + 122 map partner + 3 trigger updated_at.
-- Sinh bởi scripts/portal_master_seed/gen_portal_master_seed.py (task 20261228-refactor-amenity-business-category, D-01..D-06).
-- Chạy tay qua psql bằng role pgadmin (không dùng Flyway). Chạy lại hoàn toàn idempotent (0 dòng đổi).
-- Không UPDATE, không DROP, không có lệnh psql bắt đầu bằng \.
-- Backup khuyến nghị trước khi chạy: pg_dump -t poi_mgmt.amenity -t poi_mgmt.amenity_group.
BEGIN;
SET LOCAL TimeZone = 'UTC';
SET LOCAL search_path TO poi_mgmt;
SET LOCAL lock_timeout = '10s';
SET LOCAL statement_timeout = '120s';
LOCK TABLE business_sector, business_category, amenity_group, amenity, amenity_map_source IN SHARE ROW EXCLUSIVE MODE;

DO $$
DECLARE
    n int;
BEGIN
    IF current_schema() IS NULL THEN
        RAISE EXCEPTION 'pm_reconcile: schema trong search_path không tồn tại';
    END IF;
    IF to_regclass('amenity') IS NULL
       OR to_regclass('amenity_map_source') IS NULL
       OR to_regclass('policy') IS NULL
       OR to_regclass('business_sector') IS NULL
       OR to_regclass('business_category') IS NULL
       OR to_regclass('amenity_group') IS NULL THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu bảng trong schema %', current_schema();
    END IF;
    IF to_regprocedure('pm_set_updated_at()') IS NULL THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu pm_set_updated_at(), chạy patch_pm_updated_at_trigger.pg.sql trước';
    END IF;
    -- I-11: không xóa dòng category nào ở amenity nếu chưa có đủ trong business_category kèm nhãn vi/en/ko.
    SELECT count(*) INTO n
    FROM (
        SELECT DISTINCT a.enum_group_code, a.enum_code
        FROM amenity AS a
        WHERE a.enum_group_code IN (
            'main_category', 'core_competency', 'main_cuisine', 'business_category',
            'business_model', 'vehicle_types', 'business_type'
        )
    ) AS old_cat
    LEFT JOIN business_category AS bc
        ON bc.group_code = old_cat.enum_group_code
       AND bc.code = old_cat.enum_code
       AND bc.labels ?& ARRAY['vi', 'en', 'ko']
    WHERE bc.id IS NULL;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: % mã category ở amenity chưa khớp business_category (vi/en/ko)', n;
    END IF;
    -- I-12: chặn lệch amenity_id nếu hash đã tồn tại với amenity_id khác.
    SELECT count(*) INTO n
    FROM (
        VALUES
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', 'ffa76c88-4b71-79ed-b895-8b27f047b173'),
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', '9a85dda9-9714-6a64-35c9-6d4d77c96baa'),
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', '2c5684a2-4256-1f5b-5f2c-ccd465a9de29'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', '8cf3b126-82a8-acd3-68e4-7f7077c6cfe5'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', 'cd0c5c8a-29ee-c7cf-c1e9-4a7fbfebaac1'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', '8a22f06a-d01e-ece2-cb73-cce32e55913e'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', '5537ae7f-3212-1c47-6614-dfde52fc7861'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', 'f3d007e4-a928-1797-7ae5-71e4b6346d96'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', '283b641f-df56-e3e5-4b6d-8cec14cc6d63'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'c7f3b682-b0e3-f79d-43be-41e058d7ed8b'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'a80b0ded-9e0e-42d8-edf3-ec3bbf852435'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'd3c3b894-b802-18af-6cdf-fa3f787a37fa'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', '30a01a2b-f831-90c8-7db8-bcf488adc79c'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', '1cb672a1-44a7-8ed2-2ad2-9be8d13b2689'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', 'fb07d4d9-b62a-9603-5f80-d06f23cd2cc9'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', '8fa43640-4a14-7b73-4d0c-9dfd1d2ab765'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', 'f09f54d4-467b-f3ae-7d63-4e801ee03b95'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', 'a57d7bfa-bca2-1d1b-646f-c25c01acad5f'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'bdd5c0f8-8015-5f20-1e76-e2a521abe8c7'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'e67b8b2c-d31a-a4db-66d4-8f4c335dc014'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'c65fbbf4-a146-8093-f741-5a989826b9f3'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', 'df931bc3-148b-61c6-e681-82d9207a84a3'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', '93972c74-d079-a245-cc0c-5a8abec630cb'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', '1273a9db-de24-c8f4-bb7d-ff67264cff67'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', '657c4003-d177-73e2-c627-b13d3948c5c6'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'b8a6d705-65d0-3d0d-b9b4-932ff797c416'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'f777f14a-a822-8b33-3ed7-5824cbb3970a')
    ) AS exp(amenity_id, amenity_hash)
    INNER JOIN amenity AS a
        ON a.amenity_hash = exp.amenity_hash
       AND a.amenity_id <> exp.amenity_id;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: % amenity_hash đã tồn tại với amenity_id khác generator', n;
    END IF;
    -- Kiểm tra trôi nhãn (chỉ NOTICE, không UPDATE dòng thuộc sở hữu Portal theo I-10).
    SELECT count(*) INTO n
    FROM (
        VALUES
            ('accommodation', '{"en": "Accomodation", "ko": "숙박", "vi": "Lưu trú"}'::jsonb),
            ('attraction', '{"en": "Attraction", "ko": "관광지", "vi": "Điểm tham quan"}'::jsonb),
            ('event', '{"en": "Event", "ko": "이벤트", "vi": "Sự kiện"}'::jsonb),
            ('f_n_b', '{"en": "F&B", "ko": "식음료", "vi": "Ẩm thực"}'::jsonb),
            ('public_poi', '{"en": "Public Places", "ko": "공공장소", "vi": "Địa điểm công cộng"}'::jsonb),
            ('shopping_n_retail', '{"en": "Shopping & Retail", "ko": "쇼핑 및 리테일", "vi": "Mua sắm"}'::jsonb),
            ('spa_n_wellness', '{"en": "Spa", "ko": "스파 및 웰니스", "vi": "Spa & Wellness"}'::jsonb),
            ('tour_n_activities', '{"en": "Tour & Activities", "ko": "투어 및 액티비티", "vi": "Tour & Hoạt động"}'::jsonb),
            ('transport_on_demand', '{"en": "Transport On-demand", "ko": "이동 수단(온디맨드)", "vi": "Đưa đón"}'::jsonb),
            ('transport_route_base', '{"en": "Transport Route-base", "ko": "운송 (노선 기반)", "vi": "Vận tải"}'::jsonb),
            ('vehicle_rental', '{"en": "Vehicle Rental", "ko": "차량 대여", "vi": "Thuê phương tiện"}'::jsonb)
    ) AS exp_sec(code, labels)
    INNER JOIN business_sector AS s
        ON s.code = exp_sec.code
       AND s.labels IS DISTINCT FROM exp_sec.labels;
    IF n <> 0 THEN
        RAISE NOTICE 'pm_reconcile: % dòng business_sector có nhãn khác seed chuẩn', n;
    END IF;
    SELECT count(*) INTO n
    FROM (
        VALUES
            ('accommodation', 'accommodation-bed_n_breakfast', '{"en": "Bed & Breakfast", "ko": "B&B 숙소", "vi": "Nhà nghỉ kèm bữa sáng (B&B)"}'::jsonb),
            ('accommodation', 'accommodation-campground_glamping', '{"en": "Campground/ Glamping", "ko": "캠핑장/글램핑", "vi": "Cắm trại / Glamping"}'::jsonb),
            ('accommodation', 'accommodation-camping_cabin', '{"en": "Camping Cabin", "ko": "캠핑 캐빈", "vi": "Nhà gỗ cắm trại"}'::jsonb),
            ('accommodation', 'accommodation-cottage', '{"en": "Cottage", "ko": "코티지", "vi": "Nhà nghỉ kiểu cottage"}'::jsonb),
            ('accommodation', 'accommodation-extended_stay_hotel', '{"en": "Extended Stay Hotel", "ko": "장기 투숙 호텔", "vi": "Khách sạn lưu trú dài ngày"}'::jsonb),
            ('accommodation', 'accommodation-farmstay', '{"en": "Farmstay", "ko": "팜스테이", "vi": "Nông trại lưu trú"}'::jsonb),
            ('accommodation', 'accommodation-homestay', '{"en": "Homestay", "ko": "홈스테이", "vi": "Homestay"}'::jsonb),
            ('accommodation', 'accommodation-hostel', '{"en": "Hostel", "ko": "호스텔", "vi": "Hostel"}'::jsonb),
            ('accommodation', 'accommodation-hotel', '{"en": "Hotel", "ko": "호텔", "vi": "Khách sạn"}'::jsonb),
            ('accommodation', 'accommodation-inn', '{"en": "Inn", "ko": "여관", "vi": "Nhà trọ"}'::jsonb),
            ('accommodation', 'accommodation-lodging', '{"en": "Lodging", "ko": "숙박 시설", "vi": "Cơ sở lưu trú"}'::jsonb),
            ('accommodation', 'accommodation-mobile_home_park', '{"en": "Mobile Home Park", "ko": "이동식 주택 단지", "vi": "Khu nhà di động"}'::jsonb),
            ('accommodation', 'accommodation-motel', '{"en": "Motel", "ko": "모텔", "vi": "Motel"}'::jsonb),
            ('accommodation', 'accommodation-resort', '{"en": "Resort", "ko": "리조트", "vi": "Khu nghỉ dưỡng"}'::jsonb),
            ('attraction', 'attraction-architecture_landmark', '{"en": "Architecture-Landmark", "ko": "건축물/랜드마크", "vi": "Công trình kiến trúc"}'::jsonb),
            ('attraction', 'attraction-art_gallery', '{"en": "Art Gallery", "ko": "미술관/갤러리", "vi": "Phòng tranh / Xưởng nghệ thuật"}'::jsonb),
            ('attraction', 'attraction-art_show_performance', '{"en": "Art Show-Performance", "ko": "아트 쇼/공연", "vi": "Show diễn nghệ thuật"}'::jsonb),
            ('attraction', 'attraction-attraction', '{"en": "Attraction", "ko": "관광지", "vi": "Điểm tham quan"}'::jsonb),
            ('attraction', 'attraction-beach', '{"en": "Beach", "ko": "해변", "vi": "Bãi biển"}'::jsonb),
            ('attraction', 'attraction-botanical_garden', '{"en": "Botanical Garden", "ko": "식물원", "vi": "Vườn bách thảo"}'::jsonb),
            ('attraction', 'attraction-casino', '{"en": "Casino", "ko": "카지노", "vi": "Sòng bạc"}'::jsonb),
            ('attraction', 'attraction-cultural_center', '{"en": "Cultural Center", "ko": "문화 센터", "vi": "Trung tâm văn hóa"}'::jsonb),
            ('attraction', 'attraction-eco_tourism', '{"en": "Eco-tourism", "ko": "생태 관광지", "vi": "Khu du lịch sinh thái"}'::jsonb),
            ('attraction', 'attraction-historical_site', '{"en": "Historical Site", "ko": "역사 유적지", "vi": "Di tích lịch sử"}'::jsonb),
            ('attraction', 'attraction-indoor_entertainment', '{"en": "Indoor Entertainment", "ko": "실내 엔터테인먼트", "vi": "Giải trí trong nhà"}'::jsonb),
            ('attraction', 'attraction-museum', '{"en": "Museum", "ko": "박물관", "vi": "Bảo tàng"}'::jsonb),
            ('attraction', 'attraction-natural_feature', '{"en": "Natural Feature", "ko": "자연 경관", "vi": "Cảnh quan thiên nhiên"}'::jsonb),
            ('attraction', 'attraction-nature_reserve', '{"en": "Nature Reserve", "ko": "자연 보호 구역", "vi": "Khu bảo tồn thiên nhiên"}'::jsonb),
            ('attraction', 'attraction-observation_deck', '{"en": "Observation Deck", "ko": "전망대", "vi": "Đài quan sát"}'::jsonb),
            ('attraction', 'attraction-park', '{"en": "Park", "ko": "공원", "vi": "Công viên"}'::jsonb),
            ('attraction', 'attraction-religious_site', '{"en": "Religious Site", "ko": "종교 명소", "vi": "Địa điểm tâm linh"}'::jsonb),
            ('attraction', 'attraction-stadium', '{"en": "Stadium", "ko": "경기장", "vi": "Sân vận động"}'::jsonb),
            ('attraction', 'attraction-theme_park', '{"en": "Theme Park", "ko": "테마파크", "vi": "Công viên giải trí"}'::jsonb),
            ('attraction', 'attraction-traditional_village', '{"en": "Traditional Village", "ko": "전통 마을", "vi": "Làng nghề"}'::jsonb),
            ('attraction', 'attraction-viewpoint', '{"en": "Viewpoint", "ko": "전망 명소", "vi": "Điểm ngắm cảnh"}'::jsonb),
            ('attraction', 'attraction-water_park', '{"en": "Water Park", "ko": "워터파크", "vi": "Công viên nước"}'::jsonb),
            ('attraction', 'attraction-waterfall_cave', '{"en": "Waterfall / Cave", "ko": "폭포 / 동굴", "vi": "Thác nước / Hang động"}'::jsonb),
            ('attraction', 'attraction-zoo_aquarium', '{"en": "Zoo-Aquarium", "ko": "동물원/아쿠아리움", "vi": "Vườn thú - Thủy cung"}'::jsonb),
            ('event', 'event-arts_n_culture', '{"en": "Arts & Culture", "ko": "문화 예술", "vi": "Nghệ thuật & Văn hóa"}'::jsonb),
            ('event', 'event-education_n_business', '{"en": "Education & Business", "ko": "교육 및 비즈니스", "vi": "Giáo dục & Kinh doanh"}'::jsonb),
            ('event', 'event-festival_n_community', '{"en": "Festival & Community", "ko": "축제 및 커뮤니티", "vi": "Lễ hội & Cộng đồng"}'::jsonb),
            ('event', 'event-music_n_entertainment', '{"en": "Music & Entertainment", "ko": "음악 및 엔터테인먼트", "vi": "Âm nhạc & Giải trí"}'::jsonb),
            ('event', 'event-sports', '{"en": "Sports", "ko": "스포츠", "vi": "Thể thao"}'::jsonb),
            ('f_n_b', 'f_n_b-american', '{"en": "American", "ko": "미국 음식", "vi": "Mỹ"}'::jsonb),
            ('f_n_b', 'f_n_b-bakery_n_dessert', '{"en": "Bakery & Dessert", "ko": "베이커리 및 디저트", "vi": "Bánh & Tráng miệng"}'::jsonb),
            ('f_n_b', 'f_n_b-bar_n_pub_nightlife', '{"en": "Bar & Pub/ Nightlife", "ko": "바 & 펍 / 나이트라이프", "vi": "Bar & Pub/ Nightlife"}'::jsonb),
            ('f_n_b', 'f_n_b-barbecue_n_grill', '{"en": "Barbecue & Grill", "ko": "바비큐 & 그릴", "vi": "Nướng & BBQ"}'::jsonb),
            ('f_n_b', 'f_n_b-british_irish_restaurant', '{"en": "British & Irish Restaurant", "ko": "영국·아일랜드 식당", "vi": "Nhà hàng Anh - Ireland"}'::jsonb),
            ('f_n_b', 'f_n_b-brunch_n_breakfast', '{"en": "Brunch & Breakfast", "ko": "브런치 & 조식", "vi": "Bữa sáng & Brunch"}'::jsonb),
            ('f_n_b', 'f_n_b-buffet', '{"en": "Buffet", "ko": "뷔페", "vi": "Buffet"}'::jsonb),
            ('f_n_b', 'f_n_b-cafe', '{"en": "Cafe", "ko": "카페", "vi": "Quán cà phê"}'::jsonb),
            ('f_n_b', 'f_n_b-central_northern_european_restaurant', '{"en": "Central & Northern European Restaurant", "ko": "중북부 유럽 식당", "vi": "Nhà hàng Trung & Bắc Âu"}'::jsonb),
            ('f_n_b', 'f_n_b-chinese', '{"en": "Chinese", "ko": "중식", "vi": "Trung Quốc"}'::jsonb),
            ('f_n_b', 'f_n_b-eastern_european_restaurant', '{"en": "Eastern European Restaurant", "ko": "동유럽 식당", "vi": "Nhà hàng Đông Âu"}'::jsonb),
            ('f_n_b', 'f_n_b-f_n_b', '{"en": "F&B", "ko": "식음료", "vi": "Ẩm thực"}'::jsonb),
            ('f_n_b', 'f_n_b-fast_food', '{"en": "Fast Food", "ko": "패스트푸드", "vi": "Đồ ăn nhanh"}'::jsonb),
            ('f_n_b', 'f_n_b-fine_dining', '{"en": "Fine Dining", "ko": "파인 다이닝", "vi": "Ẩm thực cao cấp"}'::jsonb),
            ('f_n_b', 'f_n_b-french', '{"en": "French", "ko": "프랑스 음식", "vi": "Pháp"}'::jsonb),
            ('f_n_b', 'f_n_b-fusion', '{"en": "Fusion", "ko": "퓨전 요리", "vi": "Ẩm thực kết hợp (Fusion)"}'::jsonb),
            ('f_n_b', 'f_n_b-gastropub_n_brewery', '{"en": "Gastropub & Brewery", "ko": "개스트로펍 & 브루어리", "vi": "Gastropub & Nhà máy bia thủ công"}'::jsonb),
            ('f_n_b', 'f_n_b-halal', '{"en": "Halal", "ko": "할랄", "vi": "Ẩm thực Halal"}'::jsonb),
            ('f_n_b', 'f_n_b-hot_pot', '{"en": "Hot Pot", "ko": "훠궈·전골", "vi": "Lẩu"}'::jsonb),
            ('f_n_b', 'f_n_b-indian_restaurant', '{"en": "Indian Restaurant", "ko": "인도 식당", "vi": "Nhà hàng Ấn Độ"}'::jsonb),
            ('f_n_b', 'f_n_b-international', '{"en": "International", "ko": "세계 요리", "vi": "Quốc tế"}'::jsonb),
            ('f_n_b', 'f_n_b-italian', '{"en": "Italian", "ko": "이탈리아 음식", "vi": "Ý"}'::jsonb),
            ('f_n_b', 'f_n_b-japanese', '{"en": "Japanese", "ko": "일식", "vi": "Nhật Bản"}'::jsonb),
            ('f_n_b', 'f_n_b-korean', '{"en": "Korean", "ko": "한식", "vi": "Hàn Quốc"}'::jsonb),
            ('f_n_b', 'f_n_b-latin_american_restaurant', '{"en": "Latin American Restaurant", "ko": "라틴 아메리카 식당", "vi": "Nhà hàng Mỹ Latinh"}'::jsonb),
            ('f_n_b', 'f_n_b-mediterranean_restaurant', '{"en": "Mediterranean Restaurant", "ko": "지중해 식당", "vi": "Nhà hàng Địa Trung Hải"}'::jsonb),
            ('f_n_b', 'f_n_b-middle_eastern_restaurant', '{"en": "Middle Eastern Restaurant", "ko": "중동 식당", "vi": "Nhà hàng Trung Đông"}'::jsonb),
            ('f_n_b', 'f_n_b-noodle', '{"en": "Noodle", "ko": "면 요리", "vi": "Món sợi (bún, phở, mì)"}'::jsonb),
            ('f_n_b', 'f_n_b-russian_restaurant', '{"en": "Russian Restaurant", "ko": "러시아 식당", "vi": "Nhà hàng Nga"}'::jsonb),
            ('f_n_b', 'f_n_b-seafood_restaurant', '{"en": "Seafood Restaurant", "ko": "해산물 레스토랑", "vi": "Nhà hàng Hải sản"}'::jsonb),
            ('f_n_b', 'f_n_b-southeast_asian_restaurant', '{"en": "Southeast Asian Restaurant", "ko": "동남아시아 식당", "vi": "Nhà hàng Đông Nam Á"}'::jsonb),
            ('f_n_b', 'f_n_b-steak_house', '{"en": "Steak House", "ko": "스테이크 하우스", "vi": "Nhà hàng Bít tết"}'::jsonb),
            ('f_n_b', 'f_n_b-thai', '{"en": "Thai", "ko": "태국 음식", "vi": "Thái Lan"}'::jsonb),
            ('f_n_b', 'f_n_b-vegan_restaurant', '{"en": "Vegan Restaurant", "ko": "비건/채식 레스토랑", "vi": "Nhà hàng Chay"}'::jsonb),
            ('f_n_b', 'f_n_b-vietnamese', '{"en": "Vietnamese", "ko": "베트남 음식", "vi": "Việt Nam"}'::jsonb),
            ('f_n_b', 'f_n_b-western_general', '{"en": "Western General", "ko": "양식 종합", "vi": "Âu-Mỹ tổng hợp"}'::jsonb),
            ('public_poi', 'public_poi-academic_building', '{"en": "Academic Building", "ko": "교육 시설", "vi": "Cơ sở giáo dục"}'::jsonb),
            ('public_poi', 'public_poi-airport', '{"en": "Airport", "ko": "공항", "vi": "Sân bay"}'::jsonb),
            ('public_poi', 'public_poi-atm', '{"en": "ATM", "ko": "ATM(현금지급기)", "vi": "Cây ATM"}'::jsonb),
            ('public_poi', 'public_poi-bus_station', '{"en": "Bus Station", "ko": "버스 정류장", "vi": "Bến xe buýt"}'::jsonb),
            ('public_poi', 'public_poi-drugstore', '{"en": "Drugstore", "ko": "약국", "vi": "Nhà thuốc"}'::jsonb),
            ('public_poi', 'public_poi-embassy', '{"en": "Embassy", "ko": "대사관", "vi": "Đại sứ quán"}'::jsonb),
            ('public_poi', 'public_poi-ferry_terminal', '{"en": "Ferry Terminal", "ko": "페리 터미널", "vi": "Bến phà"}'::jsonb),
            ('public_poi', 'public_poi-gas_station', '{"en": "Gas Station", "ko": "주유소", "vi": "Cây xăng"}'::jsonb),
            ('public_poi', 'public_poi-government_offices', '{"en": "Government Offices", "ko": "관공서", "vi": "Cơ quan nhà nước"}'::jsonb),
            ('public_poi', 'public_poi-hospital', '{"en": "Hospital", "ko": "병원", "vi": "Bệnh viện"}'::jsonb),
            ('public_poi', 'public_poi-metro_station', '{"en": "Metro Station", "ko": "지하철역", "vi": "Ga tàu điện ngầm"}'::jsonb),
            ('public_poi', 'public_poi-police_and_fire_station', '{"en": "Police & Fire Station", "ko": "경찰서·소방서", "vi": "Đồn công an và trạm cứu hỏa"}'::jsonb),
            ('public_poi', 'public_poi-post_office', '{"en": "Post Office", "ko": "우체국", "vi": "Bưu điện"}'::jsonb),
            ('public_poi', 'public_poi-public_library', '{"en": "Public Library", "ko": "공공 도서관", "vi": "Thư viện công cộng"}'::jsonb),
            ('public_poi', 'public_poi-tourist_information', '{"en": "Tourist Information", "ko": "관광 안내소", "vi": "Trung tâm thông tin du lịch"}'::jsonb),
            ('public_poi', 'public_poi-town_square', '{"en": "Town Square", "ko": "광장", "vi": "Quảng trường"}'::jsonb),
            ('public_poi', 'public_poi-train_station', '{"en": "Train Station", "ko": "기차역", "vi": "Ga tàu hỏa"}'::jsonb),
            ('public_poi', 'public_poi-transit_station', '{"en": "Transit Station", "ko": "환승역", "vi": "Trạm trung chuyển"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-books_n_stationery', '{"en": "Books & Stationery", "ko": "도서 및 문구류", "vi": "Sách-Văn phòng phẩm"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-convenience_store', '{"en": "Convenience Store", "ko": "편의점", "vi": "Cửa hàng tiện lợi"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-cosmetics_n_beauty', '{"en": "Cosmetics & Beauty", "ko": "화장품 및 뷰티", "vi": "Mỹ phẩm & Làm đẹp"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-electronics', '{"en": "Electronics", "ko": "전자제품 및 기술", "vi": "Điện tử-Công nghệ"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-fashion_n_accessories', '{"en": "Fashion & Accessories", "ko": "패션 및 액세서리", "vi": "Thời trang & Phụ kiện"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-florist', '{"en": "Florist", "ko": "꽃집", "vi": "Cửa hàng hoa"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-home_n_decor', '{"en": "Home & Decor", "ko": "홈 및 데코 (도자기 등)", "vi": "Đồ gia dụng-Gốm sứ"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-jewelry_n_gems', '{"en": "Jewelry & Gems", "ko": "보석 및 귀금속", "vi": "Trang sức & Đá quý"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-local_night_market', '{"en": "Local/ Night Market", "ko": "전통 시장/야시장", "vi": "Chợ truyền thống/ Chợ đêm"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-local_specialty', '{"en": "Local Specialty", "ko": "지역 특산물", "vi": "Đặc sản địa phương"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-mall_supermarket', '{"en": "Mall-Supermarket", "ko": "쇼핑몰/슈퍼마켓", "vi": "TTTM-Siêu thị"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-packaged_food', '{"en": "Packaged Food", "ko": "포장 식품", "vi": "Thực phẩm đóng gói"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-shopping_n_retail', '{"en": "Shopping & Retail", "ko": "쇼핑 및 리테일", "vi": "Mua sắm"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-souvenirs_n_handicrafts', '{"en": "Souvenirs & Handicrafts", "ko": "기념품 및 수공예품", "vi": "Quà lưu niệm & Thủ công mỹ nghệ"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-sporting_goods', '{"en": "Sporting Goods", "ko": "스포츠 용품", "vi": "Dụng cụ thể thao"}'::jsonb),
            ('shopping_n_retail', 'shopping_n_retail-toy_store', '{"en": "Toy Store", "ko": "장난감 가게", "vi": "Cửa hàng đồ chơi"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-beauty_salon', '{"en": "Beauty Salon", "ko": "뷰티 살롱", "vi": "Thẩm mỹ viện"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-blind_massage', '{"en": "Blind Massage", "ko": "시각장애인 마사지", "vi": "Massage người khiếm thị"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-clinic_aesthetic_spa', '{"en": "Clinic-Aesthetic Spa", "ko": "에스테틱 클리닉(피부과/성형외과)", "vi": "Viện thẩm mỹ (Clinic-Aesthetic Spa)"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-day_spa', '{"en": "Day Spa", "ko": "데이 스파(휴식)", "vi": "Spa thư giãn (Day Spa)"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-gym_fitness', '{"en": "Gym-Fitness", "ko": "피트니스/헬스장", "vi": "Phòng Gym - Thể hình"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-hair_salon', '{"en": "Hair Salon", "ko": "헤어 살롱(미용실)", "vi": "Salon tóc"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-meditation_center', '{"en": "Meditation Center", "ko": "명상 센터", "vi": "Trung tâm Thiền"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-nail_lash_salon', '{"en": "Nail-Lash Salon", "ko": "네일 및 속눈썹 샵", "vi": "Tiệm Nail - Mi"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-onsen_jjimjilbang', '{"en": "Onsen-Jjimjilbang", "ko": "온천/찜질방", "vi": "Tắm Onsen - Xông hơi Jjimjilbang"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-swimming_pool', '{"en": "Swimming Pool", "ko": "수영장", "vi": "Hồ bơi"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-tanning_studio', '{"en": "Tanning Studio", "ko": "태닝 스튜디오", "vi": "Phòng tắm nắng"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-therapeutic_massage', '{"en": "Therapeutic Massage", "ko": "치료 마사지", "vi": "Massage trị liệu"}'::jsonb),
            ('spa_n_wellness', 'spa_n_wellness-yoga_pilates_studio', '{"en": "Yoga-Pilates Studio", "ko": "요가/필라테스 스튜디오", "vi": "Phòng tập Yoga - Pilates"}'::jsonb),
            ('transport_on_demand', 'transport_on_demand-airport_limousine_service', '{"en": "Airport Limousine Service", "ko": "공항 리무진 서비스", "vi": "Dịch vụ Limousine Sân bay"}'::jsonb),
            ('transport_on_demand', 'transport_on_demand-chauffeur_n_charter_company', '{"en": "Chauffeur & Charter Company", "ko": "운전기사 포함 차량 대여 (쇼퍼 서비스)", "vi": "Công ty Cho thuê xe kèm Tài xế (Chauffeur Service)"}'::jsonb),
            ('transport_on_demand', 'transport_on_demand-tech_hailing_platform', '{"en": "Tech-hailing Platform", "ko": "차량 호출 플랫폼 (테크 헤일링)", "vi": "Nền tảng Đặt xe công nghệ (Tech-hailing)"}'::jsonb),
            ('transport_on_demand', 'transport_on_demand-traditional_taxi', '{"en": "Traditional Taxi", "ko": "전통 택시", "vi": "Taxi Truyền thống"}'::jsonb),
            ('transport_on_demand', 'transport_on_demand-transport_on_demand', '{"en": "Transport On-demand", "ko": "이동 수단(온디맨드)", "vi": "Đưa đón"}'::jsonb),
            ('transport_route_base', 'transport_route_base-ferry', '{"en": "Ferry", "ko": "페리 (여객선)", "vi": "Phà (Ferry)"}'::jsonb),
            ('transport_route_base', 'transport_route_base-flight', '{"en": "Flight", "ko": "항공편/비행기", "vi": "Hàng không"}'::jsonb),
            ('transport_route_base', 'transport_route_base-limousine_van', '{"en": "Limousine Van", "ko": "리무진 밴", "vi": "Xe Limousine"}'::jsonb),
            ('transport_route_base', 'transport_route_base-sleeper_bus', '{"en": "Sleeper Bus", "ko": "슬리핑 버스 (침대 버스)", "vi": "Xe khách giường nằm"}'::jsonb),
            ('transport_route_base', 'transport_route_base-speedboat', '{"en": "Speedboat", "ko": "스피드보트 (쾌속선)", "vi": "Tàu cao tốc biển (Speedboat)"}'::jsonb),
            ('transport_route_base', 'transport_route_base-train', '{"en": "Train", "ko": "기차/열차", "vi": "Tàu hỏa (Train)"}'::jsonb),
            ('vehicle_rental', 'vehicle_rental-bicycle_ev_rental', '{"en": "Bicycle-EV Rental", "ko": "자전거/전기 자전거 대여", "vi": "Cho thuê xe đạp - Xe điện"}'::jsonb),
            ('vehicle_rental', 'vehicle_rental-campervan_rental', '{"en": "Campervan Rental", "ko": "캠핑카 대여", "vi": "Cho thuê xe nhà di động"}'::jsonb),
            ('vehicle_rental', 'vehicle_rental-car_with_driver', '{"en": "Car with Driver", "ko": "기사 포함 차량 대여", "vi": "Cho thuê xe có tài xế"}'::jsonb),
            ('vehicle_rental', 'vehicle_rental-motorbike_rental', '{"en": "Motorbike Rental", "ko": "오토바이 대여", "vi": "Cho thuê xe máy"}'::jsonb),
            ('vehicle_rental', 'vehicle_rental-self_drive_car_rental', '{"en": "Self-drive Car Rental", "ko": "렌터카 (자율 주행)", "vi": "Cho thuê ô tô tự lái"}'::jsonb)
    ) AS exp_cat(business_sector_code, code, labels)
    INNER JOIN business_category AS bc
        ON bc.business_sector_code = exp_cat.business_sector_code
       AND bc.code = exp_cat.code
       AND bc.labels IS DISTINCT FROM exp_cat.labels;
    IF n <> 0 THEN
        RAISE NOTICE 'pm_reconcile: % dòng business_category có nhãn khác seed chuẩn', n;
    END IF;
END $$;

-- 1. Insert-missing business_sector (11), business_category (142), amenity_group (17).
INSERT INTO business_sector (code, labels, is_active, updated_at) VALUES
    ('accommodation', '{"en": "Accomodation", "ko": "숙박", "vi": "Lưu trú"}'::jsonb, true, now()),
    ('attraction', '{"en": "Attraction", "ko": "관광지", "vi": "Điểm tham quan"}'::jsonb, true, now()),
    ('event', '{"en": "Event", "ko": "이벤트", "vi": "Sự kiện"}'::jsonb, true, now()),
    ('f_n_b', '{"en": "F&B", "ko": "식음료", "vi": "Ẩm thực"}'::jsonb, true, now()),
    ('public_poi', '{"en": "Public Places", "ko": "공공장소", "vi": "Địa điểm công cộng"}'::jsonb, true, now()),
    ('shopping_n_retail', '{"en": "Shopping & Retail", "ko": "쇼핑 및 리테일", "vi": "Mua sắm"}'::jsonb, true, now()),
    ('spa_n_wellness', '{"en": "Spa", "ko": "스파 및 웰니스", "vi": "Spa & Wellness"}'::jsonb, true, now()),
    ('tour_n_activities', '{"en": "Tour & Activities", "ko": "투어 및 액티비티", "vi": "Tour & Hoạt động"}'::jsonb, true, now()),
    ('transport_on_demand', '{"en": "Transport On-demand", "ko": "이동 수단(온디맨드)", "vi": "Đưa đón"}'::jsonb, true, now()),
    ('transport_route_base', '{"en": "Transport Route-base", "ko": "운송 (노선 기반)", "vi": "Vận tải"}'::jsonb, true, now()),
    ('vehicle_rental', '{"en": "Vehicle Rental", "ko": "차량 대여", "vi": "Thuê phương tiện"}'::jsonb, true, now())
ON CONFLICT (code) DO NOTHING;

INSERT INTO business_category (business_sector_code, group_code, code, labels, is_active, updated_at) VALUES
    ('accommodation', 'main_category', 'accommodation-bed_n_breakfast', '{"en": "Bed & Breakfast", "ko": "B&B 숙소", "vi": "Nhà nghỉ kèm bữa sáng (B&B)"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-campground_glamping', '{"en": "Campground/ Glamping", "ko": "캠핑장/글램핑", "vi": "Cắm trại / Glamping"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-camping_cabin', '{"en": "Camping Cabin", "ko": "캠핑 캐빈", "vi": "Nhà gỗ cắm trại"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-cottage', '{"en": "Cottage", "ko": "코티지", "vi": "Nhà nghỉ kiểu cottage"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-extended_stay_hotel', '{"en": "Extended Stay Hotel", "ko": "장기 투숙 호텔", "vi": "Khách sạn lưu trú dài ngày"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-farmstay', '{"en": "Farmstay", "ko": "팜스테이", "vi": "Nông trại lưu trú"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-homestay', '{"en": "Homestay", "ko": "홈스테이", "vi": "Homestay"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-hostel', '{"en": "Hostel", "ko": "호스텔", "vi": "Hostel"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-hotel', '{"en": "Hotel", "ko": "호텔", "vi": "Khách sạn"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-inn', '{"en": "Inn", "ko": "여관", "vi": "Nhà trọ"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-lodging', '{"en": "Lodging", "ko": "숙박 시설", "vi": "Cơ sở lưu trú"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-mobile_home_park', '{"en": "Mobile Home Park", "ko": "이동식 주택 단지", "vi": "Khu nhà di động"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-motel', '{"en": "Motel", "ko": "모텔", "vi": "Motel"}'::jsonb, true, now()),
    ('accommodation', 'main_category', 'accommodation-resort', '{"en": "Resort", "ko": "리조트", "vi": "Khu nghỉ dưỡng"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-architecture_landmark', '{"en": "Architecture-Landmark", "ko": "건축물/랜드마크", "vi": "Công trình kiến trúc"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-art_gallery', '{"en": "Art Gallery", "ko": "미술관/갤러리", "vi": "Phòng tranh / Xưởng nghệ thuật"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-art_show_performance', '{"en": "Art Show-Performance", "ko": "아트 쇼/공연", "vi": "Show diễn nghệ thuật"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-attraction', '{"en": "Attraction", "ko": "관광지", "vi": "Điểm tham quan"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-beach', '{"en": "Beach", "ko": "해변", "vi": "Bãi biển"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-botanical_garden', '{"en": "Botanical Garden", "ko": "식물원", "vi": "Vườn bách thảo"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-casino', '{"en": "Casino", "ko": "카지노", "vi": "Sòng bạc"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-cultural_center', '{"en": "Cultural Center", "ko": "문화 센터", "vi": "Trung tâm văn hóa"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-eco_tourism', '{"en": "Eco-tourism", "ko": "생태 관광지", "vi": "Khu du lịch sinh thái"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-historical_site', '{"en": "Historical Site", "ko": "역사 유적지", "vi": "Di tích lịch sử"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-indoor_entertainment', '{"en": "Indoor Entertainment", "ko": "실내 엔터테인먼트", "vi": "Giải trí trong nhà"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-museum', '{"en": "Museum", "ko": "박물관", "vi": "Bảo tàng"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-natural_feature', '{"en": "Natural Feature", "ko": "자연 경관", "vi": "Cảnh quan thiên nhiên"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-nature_reserve', '{"en": "Nature Reserve", "ko": "자연 보호 구역", "vi": "Khu bảo tồn thiên nhiên"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-observation_deck', '{"en": "Observation Deck", "ko": "전망대", "vi": "Đài quan sát"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-park', '{"en": "Park", "ko": "공원", "vi": "Công viên"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-religious_site', '{"en": "Religious Site", "ko": "종교 명소", "vi": "Địa điểm tâm linh"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-stadium', '{"en": "Stadium", "ko": "경기장", "vi": "Sân vận động"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-theme_park', '{"en": "Theme Park", "ko": "테마파크", "vi": "Công viên giải trí"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-traditional_village', '{"en": "Traditional Village", "ko": "전통 마을", "vi": "Làng nghề"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-viewpoint', '{"en": "Viewpoint", "ko": "전망 명소", "vi": "Điểm ngắm cảnh"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-water_park', '{"en": "Water Park", "ko": "워터파크", "vi": "Công viên nước"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-waterfall_cave', '{"en": "Waterfall / Cave", "ko": "폭포 / 동굴", "vi": "Thác nước / Hang động"}'::jsonb, true, now()),
    ('attraction', 'main_category', 'attraction-zoo_aquarium', '{"en": "Zoo-Aquarium", "ko": "동물원/아쿠아리움", "vi": "Vườn thú - Thủy cung"}'::jsonb, true, now()),
    ('event', 'core_competency', 'event-arts_n_culture', '{"en": "Arts & Culture", "ko": "문화 예술", "vi": "Nghệ thuật & Văn hóa"}'::jsonb, true, now()),
    ('event', 'core_competency', 'event-education_n_business', '{"en": "Education & Business", "ko": "교육 및 비즈니스", "vi": "Giáo dục & Kinh doanh"}'::jsonb, true, now()),
    ('event', 'core_competency', 'event-festival_n_community', '{"en": "Festival & Community", "ko": "축제 및 커뮤니티", "vi": "Lễ hội & Cộng đồng"}'::jsonb, true, now()),
    ('event', 'core_competency', 'event-music_n_entertainment', '{"en": "Music & Entertainment", "ko": "음악 및 엔터테인먼트", "vi": "Âm nhạc & Giải trí"}'::jsonb, true, now()),
    ('event', 'core_competency', 'event-sports', '{"en": "Sports", "ko": "스포츠", "vi": "Thể thao"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-american', '{"en": "American", "ko": "미국 음식", "vi": "Mỹ"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-bakery_n_dessert', '{"en": "Bakery & Dessert", "ko": "베이커리 및 디저트", "vi": "Bánh & Tráng miệng"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-bar_n_pub_nightlife', '{"en": "Bar & Pub/ Nightlife", "ko": "바 & 펍 / 나이트라이프", "vi": "Bar & Pub/ Nightlife"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-barbecue_n_grill', '{"en": "Barbecue & Grill", "ko": "바비큐 & 그릴", "vi": "Nướng & BBQ"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-british_irish_restaurant', '{"en": "British & Irish Restaurant", "ko": "영국·아일랜드 식당", "vi": "Nhà hàng Anh - Ireland"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-brunch_n_breakfast', '{"en": "Brunch & Breakfast", "ko": "브런치 & 조식", "vi": "Bữa sáng & Brunch"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-buffet', '{"en": "Buffet", "ko": "뷔페", "vi": "Buffet"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-cafe', '{"en": "Cafe", "ko": "카페", "vi": "Quán cà phê"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-central_northern_european_restaurant', '{"en": "Central & Northern European Restaurant", "ko": "중북부 유럽 식당", "vi": "Nhà hàng Trung & Bắc Âu"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-chinese', '{"en": "Chinese", "ko": "중식", "vi": "Trung Quốc"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-eastern_european_restaurant', '{"en": "Eastern European Restaurant", "ko": "동유럽 식당", "vi": "Nhà hàng Đông Âu"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-f_n_b', '{"en": "F&B", "ko": "식음료", "vi": "Ẩm thực"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-fast_food', '{"en": "Fast Food", "ko": "패스트푸드", "vi": "Đồ ăn nhanh"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-fine_dining', '{"en": "Fine Dining", "ko": "파인 다이닝", "vi": "Ẩm thực cao cấp"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-french', '{"en": "French", "ko": "프랑스 음식", "vi": "Pháp"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-fusion', '{"en": "Fusion", "ko": "퓨전 요리", "vi": "Ẩm thực kết hợp (Fusion)"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-gastropub_n_brewery', '{"en": "Gastropub & Brewery", "ko": "개스트로펍 & 브루어리", "vi": "Gastropub & Nhà máy bia thủ công"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-halal', '{"en": "Halal", "ko": "할랄", "vi": "Ẩm thực Halal"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-hot_pot', '{"en": "Hot Pot", "ko": "훠궈·전골", "vi": "Lẩu"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-indian_restaurant', '{"en": "Indian Restaurant", "ko": "인도 식당", "vi": "Nhà hàng Ấn Độ"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-international', '{"en": "International", "ko": "세계 요리", "vi": "Quốc tế"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-italian', '{"en": "Italian", "ko": "이탈리아 음식", "vi": "Ý"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-japanese', '{"en": "Japanese", "ko": "일식", "vi": "Nhật Bản"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-korean', '{"en": "Korean", "ko": "한식", "vi": "Hàn Quốc"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-latin_american_restaurant', '{"en": "Latin American Restaurant", "ko": "라틴 아메리카 식당", "vi": "Nhà hàng Mỹ Latinh"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-mediterranean_restaurant', '{"en": "Mediterranean Restaurant", "ko": "지중해 식당", "vi": "Nhà hàng Địa Trung Hải"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-middle_eastern_restaurant', '{"en": "Middle Eastern Restaurant", "ko": "중동 식당", "vi": "Nhà hàng Trung Đông"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-noodle', '{"en": "Noodle", "ko": "면 요리", "vi": "Món sợi (bún, phở, mì)"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-russian_restaurant', '{"en": "Russian Restaurant", "ko": "러시아 식당", "vi": "Nhà hàng Nga"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-seafood_restaurant', '{"en": "Seafood Restaurant", "ko": "해산물 레스토랑", "vi": "Nhà hàng Hải sản"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-southeast_asian_restaurant', '{"en": "Southeast Asian Restaurant", "ko": "동남아시아 식당", "vi": "Nhà hàng Đông Nam Á"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-steak_house', '{"en": "Steak House", "ko": "스테이크 하우스", "vi": "Nhà hàng Bít tết"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-thai', '{"en": "Thai", "ko": "태국 음식", "vi": "Thái Lan"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-vegan_restaurant', '{"en": "Vegan Restaurant", "ko": "비건/채식 레스토랑", "vi": "Nhà hàng Chay"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-vietnamese', '{"en": "Vietnamese", "ko": "베트남 음식", "vi": "Việt Nam"}'::jsonb, true, now()),
    ('f_n_b', 'main_cuisine', 'f_n_b-western_general', '{"en": "Western General", "ko": "양식 종합", "vi": "Âu-Mỹ tổng hợp"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-academic_building', '{"en": "Academic Building", "ko": "교육 시설", "vi": "Cơ sở giáo dục"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-airport', '{"en": "Airport", "ko": "공항", "vi": "Sân bay"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-atm', '{"en": "ATM", "ko": "ATM(현금지급기)", "vi": "Cây ATM"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-bus_station', '{"en": "Bus Station", "ko": "버스 정류장", "vi": "Bến xe buýt"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-drugstore', '{"en": "Drugstore", "ko": "약국", "vi": "Nhà thuốc"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-embassy', '{"en": "Embassy", "ko": "대사관", "vi": "Đại sứ quán"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-ferry_terminal', '{"en": "Ferry Terminal", "ko": "페리 터미널", "vi": "Bến phà"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-gas_station', '{"en": "Gas Station", "ko": "주유소", "vi": "Cây xăng"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-government_offices', '{"en": "Government Offices", "ko": "관공서", "vi": "Cơ quan nhà nước"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-hospital', '{"en": "Hospital", "ko": "병원", "vi": "Bệnh viện"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-metro_station', '{"en": "Metro Station", "ko": "지하철역", "vi": "Ga tàu điện ngầm"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-police_and_fire_station', '{"en": "Police & Fire Station", "ko": "경찰서·소방서", "vi": "Đồn công an và trạm cứu hỏa"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-post_office', '{"en": "Post Office", "ko": "우체국", "vi": "Bưu điện"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-public_library', '{"en": "Public Library", "ko": "공공 도서관", "vi": "Thư viện công cộng"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-tourist_information', '{"en": "Tourist Information", "ko": "관광 안내소", "vi": "Trung tâm thông tin du lịch"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-town_square', '{"en": "Town Square", "ko": "광장", "vi": "Quảng trường"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-train_station', '{"en": "Train Station", "ko": "기차역", "vi": "Ga tàu hỏa"}'::jsonb, true, now()),
    ('public_poi', 'main_category', 'public_poi-transit_station', '{"en": "Transit Station", "ko": "환승역", "vi": "Trạm trung chuyển"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-books_n_stationery', '{"en": "Books & Stationery", "ko": "도서 및 문구류", "vi": "Sách-Văn phòng phẩm"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-convenience_store', '{"en": "Convenience Store", "ko": "편의점", "vi": "Cửa hàng tiện lợi"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-cosmetics_n_beauty', '{"en": "Cosmetics & Beauty", "ko": "화장품 및 뷰티", "vi": "Mỹ phẩm & Làm đẹp"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-electronics', '{"en": "Electronics", "ko": "전자제품 및 기술", "vi": "Điện tử-Công nghệ"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-fashion_n_accessories', '{"en": "Fashion & Accessories", "ko": "패션 및 액세서리", "vi": "Thời trang & Phụ kiện"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-florist', '{"en": "Florist", "ko": "꽃집", "vi": "Cửa hàng hoa"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-home_n_decor', '{"en": "Home & Decor", "ko": "홈 및 데코 (도자기 등)", "vi": "Đồ gia dụng-Gốm sứ"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-jewelry_n_gems', '{"en": "Jewelry & Gems", "ko": "보석 및 귀금속", "vi": "Trang sức & Đá quý"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-local_night_market', '{"en": "Local/ Night Market", "ko": "전통 시장/야시장", "vi": "Chợ truyền thống/ Chợ đêm"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-local_specialty', '{"en": "Local Specialty", "ko": "지역 특산물", "vi": "Đặc sản địa phương"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-mall_supermarket', '{"en": "Mall-Supermarket", "ko": "쇼핑몰/슈퍼마켓", "vi": "TTTM-Siêu thị"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-packaged_food', '{"en": "Packaged Food", "ko": "포장 식품", "vi": "Thực phẩm đóng gói"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-shopping_n_retail', '{"en": "Shopping & Retail", "ko": "쇼핑 및 리테일", "vi": "Mua sắm"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-souvenirs_n_handicrafts', '{"en": "Souvenirs & Handicrafts", "ko": "기념품 및 수공예품", "vi": "Quà lưu niệm & Thủ công mỹ nghệ"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-sporting_goods', '{"en": "Sporting Goods", "ko": "스포츠 용품", "vi": "Dụng cụ thể thao"}'::jsonb, true, now()),
    ('shopping_n_retail', 'main_category', 'shopping_n_retail-toy_store', '{"en": "Toy Store", "ko": "장난감 가게", "vi": "Cửa hàng đồ chơi"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-beauty_salon', '{"en": "Beauty Salon", "ko": "뷰티 살롱", "vi": "Thẩm mỹ viện"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-blind_massage', '{"en": "Blind Massage", "ko": "시각장애인 마사지", "vi": "Massage người khiếm thị"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-clinic_aesthetic_spa', '{"en": "Clinic-Aesthetic Spa", "ko": "에스테틱 클리닉(피부과/성형외과)", "vi": "Viện thẩm mỹ (Clinic-Aesthetic Spa)"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-day_spa', '{"en": "Day Spa", "ko": "데이 스파(휴식)", "vi": "Spa thư giãn (Day Spa)"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-gym_fitness', '{"en": "Gym-Fitness", "ko": "피트니스/헬스장", "vi": "Phòng Gym - Thể hình"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-hair_salon', '{"en": "Hair Salon", "ko": "헤어 살롱(미용실)", "vi": "Salon tóc"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-meditation_center', '{"en": "Meditation Center", "ko": "명상 센터", "vi": "Trung tâm Thiền"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-nail_lash_salon', '{"en": "Nail-Lash Salon", "ko": "네일 및 속눈썹 샵", "vi": "Tiệm Nail - Mi"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-onsen_jjimjilbang', '{"en": "Onsen-Jjimjilbang", "ko": "온천/찜질방", "vi": "Tắm Onsen - Xông hơi Jjimjilbang"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-swimming_pool', '{"en": "Swimming Pool", "ko": "수영장", "vi": "Hồ bơi"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-tanning_studio', '{"en": "Tanning Studio", "ko": "태닝 스튜디오", "vi": "Phòng tắm nắng"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-therapeutic_massage', '{"en": "Therapeutic Massage", "ko": "치료 마사지", "vi": "Massage trị liệu"}'::jsonb, true, now()),
    ('spa_n_wellness', 'business_category', 'spa_n_wellness-yoga_pilates_studio', '{"en": "Yoga-Pilates Studio", "ko": "요가/필라테스 스튜디오", "vi": "Phòng tập Yoga - Pilates"}'::jsonb, true, now()),
    ('transport_on_demand', 'business_model', 'transport_on_demand-airport_limousine_service', '{"en": "Airport Limousine Service", "ko": "공항 리무진 서비스", "vi": "Dịch vụ Limousine Sân bay"}'::jsonb, true, now()),
    ('transport_on_demand', 'business_model', 'transport_on_demand-chauffeur_n_charter_company', '{"en": "Chauffeur & Charter Company", "ko": "운전기사 포함 차량 대여 (쇼퍼 서비스)", "vi": "Công ty Cho thuê xe kèm Tài xế (Chauffeur Service)"}'::jsonb, true, now()),
    ('transport_on_demand', 'business_model', 'transport_on_demand-tech_hailing_platform', '{"en": "Tech-hailing Platform", "ko": "차량 호출 플랫폼 (테크 헤일링)", "vi": "Nền tảng Đặt xe công nghệ (Tech-hailing)"}'::jsonb, true, now()),
    ('transport_on_demand', 'business_model', 'transport_on_demand-traditional_taxi', '{"en": "Traditional Taxi", "ko": "전통 택시", "vi": "Taxi Truyền thống"}'::jsonb, true, now()),
    ('transport_on_demand', 'business_model', 'transport_on_demand-transport_on_demand', '{"en": "Transport On-demand", "ko": "이동 수단(온디맨드)", "vi": "Đưa đón"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-ferry', '{"en": "Ferry", "ko": "페리 (여객선)", "vi": "Phà (Ferry)"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-flight', '{"en": "Flight", "ko": "항공편/비행기", "vi": "Hàng không"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-limousine_van', '{"en": "Limousine Van", "ko": "리무진 밴", "vi": "Xe Limousine"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-sleeper_bus', '{"en": "Sleeper Bus", "ko": "슬리핑 버스 (침대 버스)", "vi": "Xe khách giường nằm"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-speedboat', '{"en": "Speedboat", "ko": "스피드보트 (쾌속선)", "vi": "Tàu cao tốc biển (Speedboat)"}'::jsonb, true, now()),
    ('transport_route_base', 'vehicle_types', 'transport_route_base-train', '{"en": "Train", "ko": "기차/열차", "vi": "Tàu hỏa (Train)"}'::jsonb, true, now()),
    ('vehicle_rental', 'business_type', 'vehicle_rental-bicycle_ev_rental', '{"en": "Bicycle-EV Rental", "ko": "자전거/전기 자전거 대여", "vi": "Cho thuê xe đạp - Xe điện"}'::jsonb, true, now()),
    ('vehicle_rental', 'business_type', 'vehicle_rental-campervan_rental', '{"en": "Campervan Rental", "ko": "캠핑카 대여", "vi": "Cho thuê xe nhà di động"}'::jsonb, true, now()),
    ('vehicle_rental', 'business_type', 'vehicle_rental-car_with_driver', '{"en": "Car with Driver", "ko": "기사 포함 차량 대여", "vi": "Cho thuê xe có tài xế"}'::jsonb, true, now()),
    ('vehicle_rental', 'business_type', 'vehicle_rental-motorbike_rental', '{"en": "Motorbike Rental", "ko": "오토바이 대여", "vi": "Cho thuê xe máy"}'::jsonb, true, now()),
    ('vehicle_rental', 'business_type', 'vehicle_rental-self_drive_car_rental', '{"en": "Self-drive Car Rental", "ko": "렌터카 (자율 주행)", "vi": "Cho thuê ô tô tự lái"}'::jsonb, true, now())
ON CONFLICT (business_sector_code, code) DO NOTHING;

INSERT INTO amenity_group (code, labels, is_active, updated_at) VALUES
    ('accessibility', '{"en": "Accessibility Support", "ko": "접근성 지원", "vi": "Hỗ trợ người khuyết tật"}'::jsonb, true, now()),
    ('delivery_logistics', '{"en": "Delivery Logistics", "ko": "차량 인도 방식", "vi": "Phương thức giao nhận"}'::jsonb, true, now()),
    ('driver_and_safety_standards', '{"en": "Safety Standards", "ko": "안전 기준", "vi": "Tiêu chuẩn An toàn"}'::jsonb, true, now()),
    ('facilities_and_ambience', '{"en": "Specialty", "ko": "특징", "vi": "Đặc trưng"}'::jsonb, true, now()),
    ('facilities_and_services', '{"en": "Facilities & Services", "ko": "시설 및 서비스", "vi": "Tiện ích & Dịch vụ khách hàng"}'::jsonb, true, now()),
    ('fleet_amenities', '{"en": "Fleet Amenities", "ko": "차량 편의 시설", "vi": "Tiện nghi"}'::jsonb, true, now()),
    ('general_amenities', '{"en": "General Amenities", "ko": "일반 편의 시설", "vi": "Tiện nghi chung"}'::jsonb, true, now()),
    ('guide_languages', '{"en": "Guide Languages", "ko": "가이드 언어", "vi": "Ngôn ngữ hướng dẫn viên"}'::jsonb, true, now()),
    ('hygiene_standards', '{"en": "Hygiene Standards", "ko": "위생 기준", "vi": "Tiêu chuẩn vệ sinh"}'::jsonb, true, now()),
    ('on_board_amenities', '{"en": "Amenities", "ko": "차내 편의 시설", "vi": "Tiện nghi"}'::jsonb, true, now()),
    ('pickup_logistics', '{"en": "Pick-up Logistics", "ko": "픽업/샌딩 정책", "vi": "Chính sách Đón/Trả"}'::jsonb, true, now()),
    ('safety_and_hygiene', '{"en": "Safety & Hygiene", "ko": "안전 및 위생", "vi": "An toàn & Vệ sinh"}'::jsonb, true, now()),
    ('safety_and_support', '{"en": "Safety & Support", "ko": "안전 및 지원", "vi": "Cam kết An toàn & Hỗ trợ"}'::jsonb, true, now()),
    ('safety_standards', '{"en": "Safety Standards", "ko": "안전 기준", "vi": "Tiêu chuẩn An toàn"}'::jsonb, true, now()),
    ('space_and_services', '{"en": "Space & Services", "ko": "공간 및 서비스", "vi": "Tiện ích không gian"}'::jsonb, true, now()),
    ('specialty_tags', '{"en": "Specialty", "ko": "특징", "vi": "Đặc trưng"}'::jsonb, true, now()),
    ('specialty_topics', '{"en": "Specialty", "ko": "전문 분야", "vi": "Chủ đề chuyên môn"}'::jsonb, true, now())
ON CONFLICT (code) DO NOTHING;

-- 2. Xóa 7 group_code của business_category khỏi amenity_group (D-02).
DELETE FROM amenity_group
WHERE code IN (
    'main_category', 'core_competency', 'main_cuisine', 'business_category',
    'business_model', 'vehicle_types', 'business_type'
);

-- 3. Xóa các dòng business_category cũ khỏi amenity (D-01).
DELETE FROM amenity
WHERE enum_group_code IN (
    'main_category', 'core_competency', 'main_cuisine', 'business_category',
    'business_model', 'vehicle_types', 'business_type'
);

-- 4. Bổ sung 9 amenity Partner mới (27 dòng ngôn ngữ) với uuid5 và amenity_hash từ generator (D-03, I-12).
INSERT INTO amenity (
    amenity_id, lang, business_sector_code, business_sector, category_group_code,
    category_group, enum_group_code, amenity_group, enum_code, enum_label,
    amenity_hash, is_active, updated_at
) VALUES
    ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', 'vi', 'accommodation', 'Lưu trú', 'facilities', 'Tiện ích Cơ sở', 'accessibility', 'Hỗ trợ người khuyết tật', 'accommodation-wheelchair_accessible_entrance', 'Lối vào cho xe lăn', 'ffa76c88-4b71-79ed-b895-8b27f047b173', true, now()),
    ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', 'en', 'accommodation', 'Accomodation', 'facilities', 'Facilities', 'accessibility', 'Accessibility Support', 'accommodation-wheelchair_accessible_entrance', 'Wheelchair Accessible Entrance', '9a85dda9-9714-6a64-35c9-6d4d77c96baa', true, now()),
    ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', 'ko', 'accommodation', '숙박', 'facilities', '부대시설', 'accessibility', '접근성 지원', 'accommodation-wheelchair_accessible_entrance', '휠체어 이용 가능 입구', '2c5684a2-4256-1f5b-5f2c-ccd465a9de29', true, now()),
    ('8bfbbd24-4886-563c-84b9-27236dd8b636', 'vi', 'attraction', 'Điểm tham quan', 'facilities', 'Thông tin & Trải nghiệm', 'facilities_and_services', 'Tiện ích & Dịch vụ khách hàng', 'attraction-good_for_children', 'Phù hợp với trẻ em', '8cf3b126-82a8-acd3-68e4-7f7077c6cfe5', true, now()),
    ('8bfbbd24-4886-563c-84b9-27236dd8b636', 'en', 'attraction', 'Attraction', 'facilities', 'Information & Experience', 'facilities_and_services', 'Facilities & Services', 'attraction-good_for_children', 'Good for Children', 'cd0c5c8a-29ee-c7cf-c1e9-4a7fbfebaac1', true, now()),
    ('8bfbbd24-4886-563c-84b9-27236dd8b636', 'ko', 'attraction', '관광지', 'facilities', '정보 및 체험', 'facilities_and_services', '편의 및 고객 서비스', 'attraction-good_for_children', '어린이에게 적합', '8a22f06a-d01e-ece2-cb73-cce32e55913e', true, now()),
    ('6e7849ca-b164-5071-9963-00a4b3f6c78e', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'space_and_services', 'Tiện ích không gian', 'f_n_b-breakfast_available', 'Có phục vụ bữa sáng', '5537ae7f-3212-1c47-6614-dfde52fc7861', true, now()),
    ('6e7849ca-b164-5071-9963-00a4b3f6c78e', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'space_and_services', 'Space & Services', 'f_n_b-breakfast_available', 'Breakfast Available', 'f3d007e4-a928-1797-7ae5-71e4b6346d96', true, now()),
    ('6e7849ca-b164-5071-9963-00a4b3f6c78e', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'space_and_services', '공간 및 서비스', 'f_n_b-breakfast_available', '조식 제공', '283b641f-df56-e3e5-4b6d-8cec14cc6d63', true, now()),
    ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'space_and_services', 'Tiện ích không gian', 'f_n_b-good_for_groups', 'Phù hợp cho nhóm', 'c7f3b682-b0e3-f79d-43be-41e058d7ed8b', true, now()),
    ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'space_and_services', 'Space & Services', 'f_n_b-good_for_groups', 'Good for Groups', 'a80b0ded-9e0e-42d8-edf3-ec3bbf852435', true, now()),
    ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'space_and_services', '공간 및 서비스', 'f_n_b-good_for_groups', '단체에 적합', 'd3c3b894-b802-18af-6cdf-fa3f787a37fa', true, now()),
    ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'space_and_services', 'Tiện ích không gian', 'f_n_b-serves_alcohol', 'Có phục vụ đồ uống có cồn', '30a01a2b-f831-90c8-7db8-bcf488adc79c', true, now()),
    ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'space_and_services', 'Space & Services', 'f_n_b-serves_alcohol', 'Serves Alcohol', '1cb672a1-44a7-8ed2-2ad2-9be8d13b2689', true, now()),
    ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'space_and_services', '공간 및 서비스', 'f_n_b-serves_alcohol', '주류 제공', 'fb07d4d9-b62a-9603-5f80-d06f23cd2cc9', true, now()),
    ('83e3a6d4-b250-5c40-a922-e25228a89041', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'space_and_services', 'Tiện ích không gian', 'f_n_b-serves_coffee', 'Có phục vụ cà phê', '8fa43640-4a14-7b73-4d0c-9dfd1d2ab765', true, now()),
    ('83e3a6d4-b250-5c40-a922-e25228a89041', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'space_and_services', 'Space & Services', 'f_n_b-serves_coffee', 'Serves Coffee', 'f09f54d4-467b-f3ae-7d63-4e801ee03b95', true, now()),
    ('83e3a6d4-b250-5c40-a922-e25228a89041', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'space_and_services', '공간 및 서비스', 'f_n_b-serves_coffee', '커피 제공', 'a57d7bfa-bca2-1d1b-646f-c25c01acad5f', true, now()),
    ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'space_and_services', 'Tiện ích không gian', 'f_n_b-serves_dessert', 'Có phục vụ tráng miệng', 'bdd5c0f8-8015-5f20-1e76-e2a521abe8c7', true, now()),
    ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'space_and_services', 'Space & Services', 'f_n_b-serves_dessert', 'Serves Dessert', 'e67b8b2c-d31a-a4db-66d4-8f4c335dc014', true, now()),
    ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'space_and_services', '공간 및 서비스', 'f_n_b-serves_dessert', '디저트 제공', 'c65fbbf4-a146-8093-f741-5a989826b9f3', true, now()),
    ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', 'vi', 'f_n_b', 'Ẩm thực', 'facilities', 'Phân loại & Tiện ích', 'specialty_tags', 'Đặc trưng', 'f_n_b-casual_dining', 'Ẩm thực bình dân (Casual Dining)', 'df931bc3-148b-61c6-e681-82d9207a84a3', true, now()),
    ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', 'en', 'f_n_b', 'F&B', 'facilities', 'Classification & Amenities', 'specialty_tags', 'Specialty', 'f_n_b-casual_dining', 'Casual Dining', '93972c74-d079-a245-cc0c-5a8abec630cb', true, now()),
    ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', 'ko', 'f_n_b', '식음료', 'facilities', '분류 및 편의 시설', 'specialty_tags', '특징', 'f_n_b-casual_dining', '캐주얼 다이닝', '1273a9db-de24-c8f4-bb7d-ff67264cff67', true, now()),
    ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'vi', 'spa_n_wellness', 'Spa & Wellness', 'center_profile', 'Tiện nghi & Vệ sinh', 'facilities_and_ambience', 'Đặc trưng', 'spa_n_wellness-sauna', 'Xông hơi (Sauna)', '657c4003-d177-73e2-c627-b13d3948c5c6', true, now()),
    ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'en', 'spa_n_wellness', 'Spa', 'center_profile', 'Amenities & Hygiene', 'facilities_and_ambience', 'Specialty', 'spa_n_wellness-sauna', 'Sauna', 'b8a6d705-65d0-3d0d-b9b4-932ff797c416', true, now()),
    ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'ko', 'spa_n_wellness', '스파 및 웰니스', 'center_profile', '편의 시설 및 위생', 'facilities_and_ambience', '특징', 'spa_n_wellness-sauna', '사우나', 'f777f14a-a822-8b33-3ed7-5824cbb3970a', true, now())
ON CONFLICT ON CONSTRAINT amenity_hash_key DO NOTHING;

-- 5. Bổ sung 122 dòng map Partner còn thiếu vào amenity_map_source (D-03).
INSERT INTO amenity_map_source (
    enum_map_id, source, map_type, enum_map_value, enum_group_code, enum_code, is_active, updated_at
) VALUES
    ('39e16198-7263-5650-a147-9b81e6816d04', 'partner', 'enum', 'ATM', 'main_category', 'public_poi-atm', true, now()),
    ('71fe5193-0afc-5cf2-b167-9591921cb8d1', 'partner', 'enum', 'Academic Building', 'main_category', 'public_poi-academic_building', true, now()),
    ('dfa7123d-7f60-5a3b-8e47-e1f78d6dd4eb', 'partner', 'enum', 'Accessible Parking', 'facilities_and_services', 'attraction-wheelchair_accessible_parking', true, now()),
    ('e4425936-f024-53cd-ba5b-3803c2f3c55c', 'partner', 'enum', 'Airport', 'main_category', 'public_poi-airport', true, now()),
    ('b0a51759-176e-5e84-9d15-5baaaf80d196', 'partner', 'enum', 'Arts & Culture', 'core_competency', 'event-arts_n_culture', true, now()),
    ('73b16376-c0f1-5d63-af2e-5391d552635e', 'partner', 'enum', 'Attraction', 'main_category', 'attraction-attraction', true, now()),
    ('ff03e0ba-91da-5897-93e5-1795d9d8e1cc', 'partner', 'enum', 'Barbecue & Grill', 'main_cuisine', 'f_n_b-barbecue_n_grill', true, now()),
    ('62238af3-b629-56a0-aa87-8bc211a4d265', 'partner', 'enum', 'Beach', 'main_category', 'attraction-beach', true, now()),
    ('40ca297a-2b4d-55ca-b13d-5d3d58939d81', 'partner', 'enum', 'Beauty Salon', 'business_category', 'spa_n_wellness-beauty_salon', true, now()),
    ('67986756-9d81-58f2-870b-12caee7f6df8', 'partner', 'enum', 'Bed & Breakfast', 'main_category', 'accommodation-bed_n_breakfast', true, now()),
    ('e27fe949-14b6-5147-a5d1-2f563247a0d6', 'partner', 'enum', 'Botanical Garden', 'main_category', 'attraction-botanical_garden', true, now()),
    ('f4990965-a311-5b45-8485-2bd76fe20099', 'partner', 'enum', 'Breakfast Available', 'space_and_services', 'f_n_b-breakfast_available', true, now()),
    ('e4c12048-608d-5c71-804a-95288d48f0a5', 'partner', 'enum', 'British & Irish Restaurant', 'main_cuisine', 'f_n_b-british_irish_restaurant', true, now()),
    ('c688ac47-a4f3-5c13-bbe9-7fbff3a9b131', 'partner', 'enum', 'Brunch & Breakfast', 'main_cuisine', 'f_n_b-brunch_n_breakfast', true, now()),
    ('3104deaa-27e5-5185-b4be-bb9c5a889cb0', 'partner', 'enum', 'Buffet', 'main_cuisine', 'f_n_b-buffet', true, now()),
    ('7ccfcdf0-e881-5f22-9c3d-2a6e61fe25ff', 'partner', 'enum', 'Bus Station', 'main_category', 'public_poi-bus_station', true, now()),
    ('ccb7b4d2-fdd3-59ce-a576-a41dab159458', 'partner', 'enum', 'Bãi đậu xe', 'facilities_and_services', 'attraction-parking', true, now()),
    ('a3d96548-2107-564b-b797-661e6a7253b2', 'partner', 'enum', 'Cafe', 'main_cuisine', 'f_n_b-cafe', true, now()),
    ('bbeac96c-267f-52a0-aee8-98c464fcbed8', 'partner', 'enum', 'Café', 'main_cuisine', 'f_n_b-cafe', true, now()),
    ('80aaa2a5-ce35-54b1-86aa-01b5cf0240f4', 'partner', 'enum', 'Camping Cabin', 'main_category', 'accommodation-camping_cabin', true, now()),
    ('b37c5ec1-8e4f-58b3-8878-ba1a3cfbda65', 'partner', 'enum', 'Casual Dining', 'specialty_tags', 'f_n_b-casual_dining', true, now()),
    ('4caf6207-095a-509a-b02d-d5f7f6d62ed3', 'partner', 'enum', 'Central & Northern European Restaurant', 'main_cuisine', 'f_n_b-central_northern_european_restaurant', true, now()),
    ('9ceaf865-487f-5af5-b517-44f03552692c', 'partner', 'enum', 'Cho thuê xe lăn', 'facilities_and_services', 'attraction-wheelchair_rental', true, now()),
    ('6cb099e0-fee4-515d-8f42-311ee613eab0', 'partner', 'enum', 'Cho thuê xe đẩy trẻ em', 'facilities_and_services', 'attraction-stroller_rental', true, now()),
    ('8c8383fc-e83c-5d37-9e7c-78691700d7e3', 'partner', 'enum', 'Cottage', 'main_category', 'accommodation-cottage', true, now()),
    ('36cc4382-3fc4-5e67-b11c-09d7e2f7db17', 'partner', 'enum', 'Credit Card', 'facilities_and_services', 'shopping_n_retail-credit_card_visa_master', true, now()),
    ('39c7f4df-4406-52ee-9dae-c76412f99a52', 'partner', 'enum', 'Cultural Center', 'main_category', 'attraction-cultural_center', true, now()),
    ('c8491a09-baf5-5da6-9d0e-d106a71196b6', 'partner', 'enum', 'Cặp đôi', 'specialty_tags', 'attraction-couples', true, now()),
    ('5ed7a4c6-292b-5f99-8639-252645bfe2a8', 'partner', 'enum', 'Cửa hàng lưu niệm', 'facilities_and_services', 'attraction-gift_shop', true, now()),
    ('15bec51d-9044-5776-a2ef-3786bf9cd95d', 'partner', 'enum', 'Drugstore', 'main_category', 'public_poi-drugstore', true, now()),
    ('b8ad906b-4b04-5ba0-b750-5f62c103f100', 'partner', 'enum', 'Eastern European Restaurant', 'main_cuisine', 'f_n_b-eastern_european_restaurant', true, now()),
    ('dfd35c24-0ee5-5cab-bd76-8895cd9791dd', 'partner', 'enum', 'Education & Business', 'core_competency', 'event-education_n_business', true, now()),
    ('1fda3adb-cd13-5646-b247-76d9e504ca8b', 'partner', 'enum', 'Embassy', 'main_category', 'public_poi-embassy', true, now()),
    ('6efc57de-a161-5733-aac0-345e6e712282', 'partner', 'enum', 'Extended Stay Hotel', 'main_category', 'accommodation-extended_stay_hotel', true, now()),
    ('b43358bb-5a49-560e-bce4-3cbaf8e7e5b2', 'partner', 'enum', 'F&B', 'main_cuisine', 'f_n_b-f_n_b', true, now()),
    ('cc66e78f-4424-5bd9-af12-e622f63948f7', 'partner', 'enum', 'Farmstay', 'main_category', 'accommodation-farmstay', true, now()),
    ('9277edd6-c5da-52a9-9023-8effa1eed53a', 'partner', 'enum', 'Ferry Terminal', 'main_category', 'public_poi-ferry_terminal', true, now()),
    ('ef62a2da-8c7d-5eb1-98fa-56eb201fcd8d', 'partner', 'enum', 'Festival & Community', 'core_competency', 'event-festival_n_community', true, now()),
    ('70665b06-826a-5f29-89d1-1f901ad42f83', 'partner', 'enum', 'Fine Dining', 'main_cuisine', 'f_n_b-fine_dining', true, now()),
    ('3b043ea4-1dda-5358-99a6-fd517078e3bd', 'partner', 'enum', 'Fire Extinguishers', 'safety_and_hygiene', 'accommodation-fire_extinguisher', true, now()),
    ('af083c99-4044-56ec-8e19-c540c31363a7', 'partner', 'enum', 'Florist', 'main_category', 'shopping_n_retail-florist', true, now()),
    ('a070fa83-3786-5b1f-ae06-550bc11d98c2', 'partner', 'enum', 'Free garage parking', 'general_amenities', 'accommodation-free_garage_parking', true, now()),
    ('ce8217c1-a11b-5159-9b64-9d65a4c4d6dc', 'partner', 'enum', 'Free street parking', 'general_amenities', 'accommodation-free_street_parking', true, now()),
    ('eac4fb62-d846-50e8-8923-15d0d52c6ad5', 'partner', 'enum', 'Gas Station', 'main_category', 'public_poi-gas_station', true, now()),
    ('6c259e8f-7e0c-5f06-87bf-5b82fbcb2e15', 'partner', 'enum', 'Gastropub & Brewery', 'main_cuisine', 'f_n_b-gastropub_n_brewery', true, now()),
    ('d324e006-d10d-5785-a705-7104e1148045', 'partner', 'enum', 'Good for Children', 'facilities_and_services', 'attraction-good_for_children', true, now()),
    ('3e0b404c-b9d0-5d55-90af-b400ae91dc83', 'partner', 'enum', 'Good for Children', 'general_amenities', 'accommodation-good_for_children', true, now()),
    ('fb01c1b7-c8c8-545a-95b5-07878914ed27', 'partner', 'enum', 'Good for Groups', 'space_and_services', 'f_n_b-good_for_groups', true, now()),
    ('f7b31ecd-b59a-5c35-a696-b070af116c72', 'partner', 'enum', 'Good for children', 'general_amenities', 'accommodation-good_for_children', true, now()),
    ('420d8512-5aed-58fa-bda8-9366c32e5e46', 'partner', 'enum', 'Good for children', 'space_and_services', 'f_n_b-good_for_children', true, now()),
    ('bc614be0-a493-50d2-bca3-85c3c68bc068', 'partner', 'enum', 'Good for groups', 'general_amenities', 'accommodation-good_for_groups', true, now()),
    ('1115472a-b699-553c-8447-e05db94fe23f', 'partner', 'enum', 'Government Offices', 'main_category', 'public_poi-government_offices', true, now()),
    ('980628bb-8481-562e-98ae-4a4ae092e9a7', 'partner', 'enum', 'Halal', 'main_cuisine', 'f_n_b-halal', true, now()),
    ('1819135e-eb1f-5920-aec4-2a64bff1cb7c', 'partner', 'enum', 'Hospital', 'main_category', 'public_poi-hospital', true, now()),
    ('596d47fe-0260-5b4a-af73-86ab100015b0', 'partner', 'enum', 'Hot Pot', 'main_cuisine', 'f_n_b-hot_pot', true, now()),
    ('b79d58ba-0f30-51d5-9cb2-c84ed45d75f0', 'partner', 'enum', 'Indian Restaurant', 'main_cuisine', 'f_n_b-indian_restaurant', true, now()),
    ('c157f743-dcea-51cd-a4fa-73c69e76cd2a', 'partner', 'enum', 'Indoor Entertainment', 'main_category', 'attraction-indoor_entertainment', true, now()),
    ('5a2a5ace-32a0-5467-aea9-813ebb608a6f', 'partner', 'enum', 'Inn', 'main_category', 'accommodation-inn', true, now()),
    ('63b2f5e1-5581-5fc1-923a-3159ff6cf971', 'partner', 'enum', 'Latin American Restaurant', 'main_cuisine', 'f_n_b-latin_american_restaurant', true, now()),
    ('8ae1db8c-19c6-58ea-b12f-0fa945281899', 'partner', 'enum', 'Live music', 'facilities_and_services', 'attraction-live_music', true, now()),
    ('2ab76c34-717d-51ea-9c9b-d9c312dcadeb', 'partner', 'enum', 'Live music', 'general_amenities', 'accommodation-live_music', true, now()),
    ('94127278-ca76-5760-97af-c7441cc52d57', 'partner', 'enum', 'Lodging', 'main_category', 'accommodation-lodging', true, now()),
    ('0cadc8f3-177a-517b-9d23-8d3828f28f90', 'partner', 'enum', 'Mediterranean Restaurant', 'main_cuisine', 'f_n_b-mediterranean_restaurant', true, now()),
    ('4a748a1a-95ab-5ef5-97d9-9ee3a7e65b8a', 'partner', 'enum', 'Metro Station', 'main_category', 'public_poi-metro_station', true, now()),
    ('7c76aed9-69a8-5828-b8b4-c44afb82e593', 'partner', 'enum', 'Middle Eastern Restaurant', 'main_cuisine', 'f_n_b-middle_eastern_restaurant', true, now()),
    ('1cb888f9-6b34-5af4-aa56-f43015429c54', 'partner', 'enum', 'Mobile Home Park', 'main_category', 'accommodation-mobile_home_park', true, now()),
    ('f0d92482-60d5-574d-8ef9-2a30163ae0b4', 'partner', 'enum', 'Music & Entertainment', 'core_competency', 'event-music_n_entertainment', true, now()),
    ('7a424f0a-4620-5623-b28e-8f6cb1b154f4', 'partner', 'enum', 'Natural Feature', 'main_category', 'attraction-natural_feature', true, now()),
    ('1c3f9133-f9dd-56ce-a827-beb97359138f', 'partner', 'enum', 'Ngoài trời', 'specialty_tags', 'attraction-outdoor', true, now()),
    ('4c3fea2d-79cc-5ba6-a0d2-4fd0f360bda6', 'partner', 'enum', 'Nhà hàng - Quán ăn', 'facilities_and_services', 'attraction-restaurant_cafe', true, now()),
    ('19c76e6d-8e20-5e75-a434-11811a897eb6', 'partner', 'enum', 'Nhóm bạn', 'specialty_tags', 'attraction-group', true, now()),
    ('1d0a4664-e316-58c1-bda9-d94c1e26b6e7', 'partner', 'enum', 'Noodle', 'main_cuisine', 'f_n_b-noodle', true, now()),
    ('b8604016-c5d9-5714-8451-2a902667ec45', 'partner', 'enum', 'Observation Deck', 'main_category', 'attraction-observation_deck', true, now()),
    ('5a18b72d-129a-5843-97e7-6e54b44accc8', 'partner', 'enum', 'On-call Doctor', 'safety_and_hygiene', 'accommodation-doctor_on_call', true, now()),
    ('bf1bd1fa-ea57-52b8-a656-e4e00d689ac1', 'partner', 'enum', 'Outdoor seating', 'general_amenities', 'accommodation-outdoor_seating', true, now()),
    ('36d02118-873d-5419-83c2-1a82ebeca66a', 'partner', 'enum', 'Paid garage parking', 'general_amenities', 'accommodation-paid_garage_parking', true, now()),
    ('95141dca-3115-55ad-a04b-2b7ef5abfe76', 'partner', 'enum', 'Park', 'main_category', 'attraction-park', true, now()),
    ('8c3e6178-89ec-5c1c-945d-6b1698441bb6', 'partner', 'enum', 'Parking for Disabled', 'accessibility', 'accommodation-accessible_parking', true, now()),
    ('4f7be40e-ce88-52c3-8ab7-3a61335d9fd6', 'partner', 'enum', 'Phòng y tế', 'facilities_and_services', 'attraction-first_aid_room', true, now()),
    ('21731cae-ff03-5ab8-9027-2509304eebc2', 'partner', 'enum', 'Police & Fire Station', 'main_category', 'public_poi-police_and_fire_station', true, now()),
    ('198c45e0-3c1d-555e-88a2-1ac7af273b09', 'partner', 'enum', 'Post Office', 'main_category', 'public_poi-post_office', true, now()),
    ('31d23606-1a74-58f1-8078-901745959927', 'partner', 'enum', 'Private Room', 'facilities_and_ambience', 'spa_n_wellness-private_dining_room_vip', true, now()),
    ('b7e7c307-83a3-50d6-beac-68743364043a', 'partner', 'enum', 'Public Library', 'main_category', 'public_poi-public_library', true, now()),
    ('c5c0c3fe-551e-5696-844f-afd300f2fa01', 'partner', 'enum', 'Restroom', 'facilities_and_services', 'attraction-restroom', true, now()),
    ('6a5989e1-c42c-5d66-a7a6-8ce085886378', 'partner', 'enum', 'Restroom', 'general_amenities', 'accommodation-restroom', true, now()),
    ('4a6facbe-4ee3-54bf-b55f-9a4b3f4d08eb', 'partner', 'enum', 'Restroom', 'space_and_services', 'f_n_b-restroom', true, now()),
    ('b7c13b76-acec-55d8-b489-3bbd820dcb1c', 'partner', 'enum', 'Russian Restaurant', 'main_cuisine', 'f_n_b-russian_restaurant', true, now()),
    ('6f9dd181-436b-5308-8dff-66c96495cdc0', 'partner', 'enum', 'Sauna', 'facilities_and_ambience', 'spa_n_wellness-sauna', true, now()),
    ('b20bb5c4-bc8d-512f-baae-1fa93cf8f289', 'partner', 'enum', 'Serves Alcohol', 'space_and_services', 'f_n_b-serves_alcohol', true, now()),
    ('a48c63e9-954f-54be-abaf-58a411c1aee9', 'partner', 'enum', 'Serves Coffee', 'space_and_services', 'f_n_b-serves_coffee', true, now()),
    ('b40ffa72-1d51-557d-859b-3a42bb83e9ad', 'partner', 'enum', 'Serves Dessert', 'space_and_services', 'f_n_b-serves_dessert', true, now()),
    ('64fdd0be-d9ba-557c-840f-24990b8741a8', 'partner', 'enum', 'Shopping & Retail', 'main_category', 'shopping_n_retail-shopping_n_retail', true, now()),
    ('4be7384f-effd-5ab2-9909-6a928b09c506', 'partner', 'enum', 'Southeast Asian Restaurant', 'main_cuisine', 'f_n_b-southeast_asian_restaurant', true, now()),
    ('daba846f-8115-562c-9586-603127643453', 'partner', 'enum', 'Sports', 'core_competency', 'event-sports', true, now()),
    ('2b3bc84c-64a4-563d-8af6-e59e4a6c3813', 'partner', 'enum', 'Stadium', 'main_category', 'attraction-stadium', true, now()),
    ('536a044f-7702-50c6-b2f2-b8d685462b3b', 'partner', 'enum', 'Steak House', 'main_cuisine', 'f_n_b-steak_house', true, now()),
    ('0dc69549-0452-5374-af43-cb86addf9006', 'partner', 'enum', 'Swimming Pool', 'business_category', 'spa_n_wellness-swimming_pool', true, now()),
    ('263c9bc9-8c77-5eab-9aa2-98761305ae9e', 'partner', 'enum', 'Tanning Studio', 'business_category', 'spa_n_wellness-tanning_studio', true, now()),
    ('1f6acda0-55f4-535f-a7d3-3851c735d53d', 'partner', 'enum', 'Thân thiện với gia đình', 'specialty_tags', 'attraction-family_friendly', true, now()),
    ('bf21d8ae-ef6e-54ec-95ff-513e074ebdc4', 'partner', 'enum', 'Tourist Information', 'main_category', 'public_poi-tourist_information', true, now()),
    ('a59cdfa6-27b8-5b54-884f-1c0169ffb6ab', 'partner', 'enum', 'Town Square', 'main_category', 'public_poi-town_square', true, now()),
    ('37a1e6ef-1451-5086-8197-a95a1412584c', 'partner', 'enum', 'Toy Store', 'main_category', 'shopping_n_retail-toy_store', true, now()),
    ('081a4ebc-b383-534f-9bad-327aab199f2e', 'partner', 'enum', 'Train Station', 'main_category', 'public_poi-train_station', true, now()),
    ('78aa24ab-b4d2-565a-adeb-077d2cbb5d66', 'partner', 'enum', 'Transit Station', 'main_category', 'public_poi-transit_station', true, now()),
    ('a05bbad7-3785-50d0-bc62-9edb402890e9', 'partner', 'enum', 'Transport On-demand', 'business_model', 'transport_on_demand-transport_on_demand', true, now()),
    ('65c35567-2104-5d19-8964-07ddd4b28851', 'partner', 'enum', 'Trong nhà', 'specialty_tags', 'attraction-indoor', true, now()),
    ('a8f6816b-4de8-50a5-a8a4-5d1cfad60c0a', 'partner', 'enum', 'Tương tác', 'specialty_tags', 'attraction-interactive', true, now()),
    ('4c693645-1603-5ca5-8b99-f79f535e5a9b', 'partner', 'enum', 'Tủ gửi đồ (Lockers)', 'facilities_and_services', 'attraction-lockers', true, now()),
    ('b10f6468-3596-5b63-8740-c2ef5462b5eb', 'partner', 'enum', 'VIP Suite', 'facilities_and_ambience', 'spa_n_wellness-private_dining_room_vip', true, now()),
    ('c86595bb-ae11-54f2-a626-22866c261902', 'partner', 'enum', 'Valet parking', 'general_amenities', 'accommodation-valet_parking', true, now()),
    ('84fc6fa3-e430-58dc-97a4-26709d588d7c', 'partner', 'enum', 'Viewpoint', 'main_category', 'attraction-viewpoint', true, now()),
    ('ca45be79-1417-5d95-8133-03d2ab3170cf', 'partner', 'enum', 'Waterfall / Cave', 'main_category', 'attraction-waterfall_cave', true, now()),
    ('cfda1296-fed1-580b-a355-1a8c9d58bcbb', 'partner', 'enum', 'Wheelchair Accessible Entrance', 'accessibility', 'accommodation-wheelchair_accessible_entrance', true, now()),
    ('56f28db1-6c9d-521c-9270-37c95797f018', 'partner', 'enum', 'Wheelchair Accessible Restroom', 'facilities_and_services', 'attraction-wheelchair_accessible_restroom', true, now()),
    ('b5122c7f-15dc-514f-aef2-5a1d180f6fbf', 'partner', 'enum', 'Wheelchair Ramps', 'accessibility', 'accommodation-wheelchair_path', true, now()),
    ('e15388f3-476c-5376-a6b3-537fc1cf21c4', 'partner', 'enum', 'Wheelchair-accessible elevator', 'accessibility', 'accommodation-wheelchair_accessible_elevator', true, now()),
    ('e6728b5a-1d95-5f1d-863c-977fb9a96e0d', 'partner', 'enum', 'Wheelchair-accessible entrance', 'facilities_and_services', 'attraction-wheelchair_accessible_entrance', true, now()),
    ('8997b0f8-9a3a-5587-b828-f688d2397fde', 'partner', 'enum', 'Wheelchair-accessible parking', 'facilities_and_services', 'attraction-wheelchair_accessible_parking', true, now()),
    ('07719e10-1984-5fd0-bbb5-da50bb3bfad3', 'partner', 'enum', 'Wheelchair-accessible restroom', 'facilities_and_services', 'attraction-wheelchair_accessible_restroom', true, now()),
    ('acdf6b3c-864b-56f6-b5d2-e89f9fb0ec3f', 'partner', 'enum', 'Wheelchair-accessible seating', 'accessibility', 'accommodation-wheelchair_accessible_seating', true, now()),
    ('2c758182-4708-5e48-bba9-3b151b5b0a52', 'partner', 'enum', 'Wi-Fi miễn phí', 'facilities_and_services', 'attraction-free_wi_fi', true, now()),
    ('5da9c8b2-f38d-5dc8-9f8b-bcc6c37a36c4', 'partner', 'enum', 'WiFi', 'on_board_amenities', 'transport_route_base-free_wi_fi', true, now())
ON CONFLICT ON CONSTRAINT amenity_map_source_bk_key DO NOTHING;

-- 6. Gắn 3 trigger BEFORE UPDATE updated_at cho 3 bảng mới (idempotent qua pg_trigger).
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger AS t
        WHERE NOT t.tgisinternal
          AND t.tgrelid = 'business_sector'::regclass
          AND t.tgname = 'business_sector_set_updated_at'
    ) THEN
        CREATE TRIGGER business_sector_set_updated_at
            BEFORE UPDATE ON business_sector
            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger AS t
        WHERE NOT t.tgisinternal
          AND t.tgrelid = 'business_category'::regclass
          AND t.tgname = 'business_category_set_updated_at'
    ) THEN
        CREATE TRIGGER business_category_set_updated_at
            BEFORE UPDATE ON business_category
            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger AS t
        WHERE NOT t.tgisinternal
          AND t.tgrelid = 'amenity_group'::regclass
          AND t.tgname = 'amenity_group_set_updated_at'
    ) THEN
        CREATE TRIGGER amenity_group_set_updated_at
            BEFORE UPDATE ON amenity_group
            FOR EACH ROW EXECUTE FUNCTION pm_set_updated_at();
    END IF;
END $$;

-- Post-checks cuối trạng thái (I-10): sai bất kỳ điều kiện nào sẽ ROLLBACK.
DO $$
DECLARE
    n int;
BEGIN
    SELECT count(*) INTO n FROM amenity AS a
    WHERE a.enum_group_code IN (
        'main_category', 'core_competency', 'main_cuisine', 'business_category',
        'business_model', 'vehicle_types', 'business_type'
    );
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: còn % dòng category trong amenity', n;
    END IF;
    SELECT count(*) INTO n FROM amenity_group AS g
    WHERE g.code IN (
        'main_category', 'core_competency', 'main_cuisine', 'business_category',
        'business_model', 'vehicle_types', 'business_type'
    );
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: còn % nhóm category trong amenity_group', n;
    END IF;
    SELECT count(*) INTO n FROM (
        VALUES
            ('accessibility'),
            ('delivery_logistics'),
            ('driver_and_safety_standards'),
            ('facilities_and_ambience'),
            ('facilities_and_services'),
            ('fleet_amenities'),
            ('general_amenities'),
            ('guide_languages'),
            ('hygiene_standards'),
            ('on_board_amenities'),
            ('pickup_logistics'),
            ('safety_and_hygiene'),
            ('safety_and_support'),
            ('safety_standards'),
            ('space_and_services'),
            ('specialty_tags'),
            ('specialty_topics')
    ) AS exp_grp(code)
    LEFT JOIN amenity_group AS g ON g.code = exp_grp.code
    WHERE g.id IS NULL;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu % mã amenity_group chuẩn', n;
    END IF;
    SELECT count(*) INTO n FROM (
        VALUES
            ('accommodation', 'main_category', 'accommodation-bed_n_breakfast'),
            ('accommodation', 'main_category', 'accommodation-campground_glamping'),
            ('accommodation', 'main_category', 'accommodation-camping_cabin'),
            ('accommodation', 'main_category', 'accommodation-cottage'),
            ('accommodation', 'main_category', 'accommodation-extended_stay_hotel'),
            ('accommodation', 'main_category', 'accommodation-farmstay'),
            ('accommodation', 'main_category', 'accommodation-homestay'),
            ('accommodation', 'main_category', 'accommodation-hostel'),
            ('accommodation', 'main_category', 'accommodation-hotel'),
            ('accommodation', 'main_category', 'accommodation-inn'),
            ('accommodation', 'main_category', 'accommodation-lodging'),
            ('accommodation', 'main_category', 'accommodation-mobile_home_park'),
            ('accommodation', 'main_category', 'accommodation-motel'),
            ('accommodation', 'main_category', 'accommodation-resort'),
            ('attraction', 'main_category', 'attraction-architecture_landmark'),
            ('attraction', 'main_category', 'attraction-art_gallery'),
            ('attraction', 'main_category', 'attraction-art_show_performance'),
            ('attraction', 'main_category', 'attraction-attraction'),
            ('attraction', 'main_category', 'attraction-beach'),
            ('attraction', 'main_category', 'attraction-botanical_garden'),
            ('attraction', 'main_category', 'attraction-casino'),
            ('attraction', 'main_category', 'attraction-cultural_center'),
            ('attraction', 'main_category', 'attraction-eco_tourism'),
            ('attraction', 'main_category', 'attraction-historical_site'),
            ('attraction', 'main_category', 'attraction-indoor_entertainment'),
            ('attraction', 'main_category', 'attraction-museum'),
            ('attraction', 'main_category', 'attraction-natural_feature'),
            ('attraction', 'main_category', 'attraction-nature_reserve'),
            ('attraction', 'main_category', 'attraction-observation_deck'),
            ('attraction', 'main_category', 'attraction-park'),
            ('attraction', 'main_category', 'attraction-religious_site'),
            ('attraction', 'main_category', 'attraction-stadium'),
            ('attraction', 'main_category', 'attraction-theme_park'),
            ('attraction', 'main_category', 'attraction-traditional_village'),
            ('attraction', 'main_category', 'attraction-viewpoint'),
            ('attraction', 'main_category', 'attraction-water_park'),
            ('attraction', 'main_category', 'attraction-waterfall_cave'),
            ('attraction', 'main_category', 'attraction-zoo_aquarium'),
            ('event', 'core_competency', 'event-arts_n_culture'),
            ('event', 'core_competency', 'event-education_n_business'),
            ('event', 'core_competency', 'event-festival_n_community'),
            ('event', 'core_competency', 'event-music_n_entertainment'),
            ('event', 'core_competency', 'event-sports'),
            ('f_n_b', 'main_cuisine', 'f_n_b-american'),
            ('f_n_b', 'main_cuisine', 'f_n_b-bakery_n_dessert'),
            ('f_n_b', 'main_cuisine', 'f_n_b-bar_n_pub_nightlife'),
            ('f_n_b', 'main_cuisine', 'f_n_b-barbecue_n_grill'),
            ('f_n_b', 'main_cuisine', 'f_n_b-british_irish_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-brunch_n_breakfast'),
            ('f_n_b', 'main_cuisine', 'f_n_b-buffet'),
            ('f_n_b', 'main_cuisine', 'f_n_b-cafe'),
            ('f_n_b', 'main_cuisine', 'f_n_b-central_northern_european_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-chinese'),
            ('f_n_b', 'main_cuisine', 'f_n_b-eastern_european_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-f_n_b'),
            ('f_n_b', 'main_cuisine', 'f_n_b-fast_food'),
            ('f_n_b', 'main_cuisine', 'f_n_b-fine_dining'),
            ('f_n_b', 'main_cuisine', 'f_n_b-french'),
            ('f_n_b', 'main_cuisine', 'f_n_b-fusion'),
            ('f_n_b', 'main_cuisine', 'f_n_b-gastropub_n_brewery'),
            ('f_n_b', 'main_cuisine', 'f_n_b-halal'),
            ('f_n_b', 'main_cuisine', 'f_n_b-hot_pot'),
            ('f_n_b', 'main_cuisine', 'f_n_b-indian_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-international'),
            ('f_n_b', 'main_cuisine', 'f_n_b-italian'),
            ('f_n_b', 'main_cuisine', 'f_n_b-japanese'),
            ('f_n_b', 'main_cuisine', 'f_n_b-korean'),
            ('f_n_b', 'main_cuisine', 'f_n_b-latin_american_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-mediterranean_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-middle_eastern_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-noodle'),
            ('f_n_b', 'main_cuisine', 'f_n_b-russian_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-seafood_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-southeast_asian_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-steak_house'),
            ('f_n_b', 'main_cuisine', 'f_n_b-thai'),
            ('f_n_b', 'main_cuisine', 'f_n_b-vegan_restaurant'),
            ('f_n_b', 'main_cuisine', 'f_n_b-vietnamese'),
            ('f_n_b', 'main_cuisine', 'f_n_b-western_general'),
            ('public_poi', 'main_category', 'public_poi-academic_building'),
            ('public_poi', 'main_category', 'public_poi-airport'),
            ('public_poi', 'main_category', 'public_poi-atm'),
            ('public_poi', 'main_category', 'public_poi-bus_station'),
            ('public_poi', 'main_category', 'public_poi-drugstore'),
            ('public_poi', 'main_category', 'public_poi-embassy'),
            ('public_poi', 'main_category', 'public_poi-ferry_terminal'),
            ('public_poi', 'main_category', 'public_poi-gas_station'),
            ('public_poi', 'main_category', 'public_poi-government_offices'),
            ('public_poi', 'main_category', 'public_poi-hospital'),
            ('public_poi', 'main_category', 'public_poi-metro_station'),
            ('public_poi', 'main_category', 'public_poi-police_and_fire_station'),
            ('public_poi', 'main_category', 'public_poi-post_office'),
            ('public_poi', 'main_category', 'public_poi-public_library'),
            ('public_poi', 'main_category', 'public_poi-tourist_information'),
            ('public_poi', 'main_category', 'public_poi-town_square'),
            ('public_poi', 'main_category', 'public_poi-train_station'),
            ('public_poi', 'main_category', 'public_poi-transit_station'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-books_n_stationery'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-convenience_store'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-cosmetics_n_beauty'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-electronics'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-fashion_n_accessories'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-florist'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-home_n_decor'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-jewelry_n_gems'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-local_night_market'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-local_specialty'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-mall_supermarket'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-packaged_food'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-shopping_n_retail'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-souvenirs_n_handicrafts'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-sporting_goods'),
            ('shopping_n_retail', 'main_category', 'shopping_n_retail-toy_store'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-beauty_salon'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-blind_massage'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-clinic_aesthetic_spa'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-day_spa'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-gym_fitness'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-hair_salon'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-meditation_center'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-nail_lash_salon'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-onsen_jjimjilbang'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-swimming_pool'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-tanning_studio'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-therapeutic_massage'),
            ('spa_n_wellness', 'business_category', 'spa_n_wellness-yoga_pilates_studio'),
            ('transport_on_demand', 'business_model', 'transport_on_demand-airport_limousine_service'),
            ('transport_on_demand', 'business_model', 'transport_on_demand-chauffeur_n_charter_company'),
            ('transport_on_demand', 'business_model', 'transport_on_demand-tech_hailing_platform'),
            ('transport_on_demand', 'business_model', 'transport_on_demand-traditional_taxi'),
            ('transport_on_demand', 'business_model', 'transport_on_demand-transport_on_demand'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-ferry'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-flight'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-limousine_van'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-sleeper_bus'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-speedboat'),
            ('transport_route_base', 'vehicle_types', 'transport_route_base-train'),
            ('vehicle_rental', 'business_type', 'vehicle_rental-bicycle_ev_rental'),
            ('vehicle_rental', 'business_type', 'vehicle_rental-campervan_rental'),
            ('vehicle_rental', 'business_type', 'vehicle_rental-car_with_driver'),
            ('vehicle_rental', 'business_type', 'vehicle_rental-motorbike_rental'),
            ('vehicle_rental', 'business_type', 'vehicle_rental-self_drive_car_rental')
    ) AS exp_cat(business_sector_code, group_code, code)
    LEFT JOIN business_category AS bc
        ON bc.business_sector_code = exp_cat.business_sector_code
       AND bc.code = exp_cat.code
       AND bc.group_code = exp_cat.group_code
    WHERE bc.id IS NULL;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu hoặc sai group_code ở % dòng business_category chuẩn', n;
    END IF;
    SELECT count(*) INTO n FROM (
        VALUES
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', 'ffa76c88-4b71-79ed-b895-8b27f047b173'),
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', '9a85dda9-9714-6a64-35c9-6d4d77c96baa'),
            ('85f0215d-2542-58f8-a8ba-fa42dc8a0d9d', '2c5684a2-4256-1f5b-5f2c-ccd465a9de29'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', '8cf3b126-82a8-acd3-68e4-7f7077c6cfe5'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', 'cd0c5c8a-29ee-c7cf-c1e9-4a7fbfebaac1'),
            ('8bfbbd24-4886-563c-84b9-27236dd8b636', '8a22f06a-d01e-ece2-cb73-cce32e55913e'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', '5537ae7f-3212-1c47-6614-dfde52fc7861'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', 'f3d007e4-a928-1797-7ae5-71e4b6346d96'),
            ('6e7849ca-b164-5071-9963-00a4b3f6c78e', '283b641f-df56-e3e5-4b6d-8cec14cc6d63'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'c7f3b682-b0e3-f79d-43be-41e058d7ed8b'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'a80b0ded-9e0e-42d8-edf3-ec3bbf852435'),
            ('d60d08be-72d1-5580-aade-cebb5ac51d82', 'd3c3b894-b802-18af-6cdf-fa3f787a37fa'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', '30a01a2b-f831-90c8-7db8-bcf488adc79c'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', '1cb672a1-44a7-8ed2-2ad2-9be8d13b2689'),
            ('8c2c9e1d-3508-51a9-b3f2-1ea44175c366', 'fb07d4d9-b62a-9603-5f80-d06f23cd2cc9'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', '8fa43640-4a14-7b73-4d0c-9dfd1d2ab765'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', 'f09f54d4-467b-f3ae-7d63-4e801ee03b95'),
            ('83e3a6d4-b250-5c40-a922-e25228a89041', 'a57d7bfa-bca2-1d1b-646f-c25c01acad5f'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'bdd5c0f8-8015-5f20-1e76-e2a521abe8c7'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'e67b8b2c-d31a-a4db-66d4-8f4c335dc014'),
            ('fd9cb644-d516-5a0e-bee3-bb7b64d1b8ee', 'c65fbbf4-a146-8093-f741-5a989826b9f3'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', 'df931bc3-148b-61c6-e681-82d9207a84a3'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', '93972c74-d079-a245-cc0c-5a8abec630cb'),
            ('6befaf17-6a94-5ab4-aeee-4b953fa8db05', '1273a9db-de24-c8f4-bb7d-ff67264cff67'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', '657c4003-d177-73e2-c627-b13d3948c5c6'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'b8a6d705-65d0-3d0d-b9b4-932ff797c416'),
            ('e677f957-5697-5f8f-ac1c-d36865285bdd', 'f777f14a-a822-8b33-3ed7-5824cbb3970a')
    ) AS exp_am(amenity_id, amenity_hash)
    LEFT JOIN amenity AS a
        ON a.amenity_hash = exp_am.amenity_hash
       AND a.amenity_id = exp_am.amenity_id
    WHERE a.amenity_id IS NULL;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu hoặc sai amenity_id ở %/27 dòng amenity mới', n;
    END IF;
    SELECT count(*) INTO n FROM (
        VALUES
            ('partner', 'enum', 'ATM', 'main_category', 'public_poi-atm'),
            ('partner', 'enum', 'Academic Building', 'main_category', 'public_poi-academic_building'),
            ('partner', 'enum', 'Accessible Parking', 'facilities_and_services', 'attraction-wheelchair_accessible_parking'),
            ('partner', 'enum', 'Airport', 'main_category', 'public_poi-airport'),
            ('partner', 'enum', 'Arts & Culture', 'core_competency', 'event-arts_n_culture'),
            ('partner', 'enum', 'Attraction', 'main_category', 'attraction-attraction'),
            ('partner', 'enum', 'Barbecue & Grill', 'main_cuisine', 'f_n_b-barbecue_n_grill'),
            ('partner', 'enum', 'Beach', 'main_category', 'attraction-beach'),
            ('partner', 'enum', 'Beauty Salon', 'business_category', 'spa_n_wellness-beauty_salon'),
            ('partner', 'enum', 'Bed & Breakfast', 'main_category', 'accommodation-bed_n_breakfast'),
            ('partner', 'enum', 'Botanical Garden', 'main_category', 'attraction-botanical_garden'),
            ('partner', 'enum', 'Breakfast Available', 'space_and_services', 'f_n_b-breakfast_available'),
            ('partner', 'enum', 'British & Irish Restaurant', 'main_cuisine', 'f_n_b-british_irish_restaurant'),
            ('partner', 'enum', 'Brunch & Breakfast', 'main_cuisine', 'f_n_b-brunch_n_breakfast'),
            ('partner', 'enum', 'Buffet', 'main_cuisine', 'f_n_b-buffet'),
            ('partner', 'enum', 'Bus Station', 'main_category', 'public_poi-bus_station'),
            ('partner', 'enum', 'Bãi đậu xe', 'facilities_and_services', 'attraction-parking'),
            ('partner', 'enum', 'Cafe', 'main_cuisine', 'f_n_b-cafe'),
            ('partner', 'enum', 'Café', 'main_cuisine', 'f_n_b-cafe'),
            ('partner', 'enum', 'Camping Cabin', 'main_category', 'accommodation-camping_cabin'),
            ('partner', 'enum', 'Casual Dining', 'specialty_tags', 'f_n_b-casual_dining'),
            ('partner', 'enum', 'Central & Northern European Restaurant', 'main_cuisine', 'f_n_b-central_northern_european_restaurant'),
            ('partner', 'enum', 'Cho thuê xe lăn', 'facilities_and_services', 'attraction-wheelchair_rental'),
            ('partner', 'enum', 'Cho thuê xe đẩy trẻ em', 'facilities_and_services', 'attraction-stroller_rental'),
            ('partner', 'enum', 'Cottage', 'main_category', 'accommodation-cottage'),
            ('partner', 'enum', 'Credit Card', 'facilities_and_services', 'shopping_n_retail-credit_card_visa_master'),
            ('partner', 'enum', 'Cultural Center', 'main_category', 'attraction-cultural_center'),
            ('partner', 'enum', 'Cặp đôi', 'specialty_tags', 'attraction-couples'),
            ('partner', 'enum', 'Cửa hàng lưu niệm', 'facilities_and_services', 'attraction-gift_shop'),
            ('partner', 'enum', 'Drugstore', 'main_category', 'public_poi-drugstore'),
            ('partner', 'enum', 'Eastern European Restaurant', 'main_cuisine', 'f_n_b-eastern_european_restaurant'),
            ('partner', 'enum', 'Education & Business', 'core_competency', 'event-education_n_business'),
            ('partner', 'enum', 'Embassy', 'main_category', 'public_poi-embassy'),
            ('partner', 'enum', 'Extended Stay Hotel', 'main_category', 'accommodation-extended_stay_hotel'),
            ('partner', 'enum', 'F&B', 'main_cuisine', 'f_n_b-f_n_b'),
            ('partner', 'enum', 'Farmstay', 'main_category', 'accommodation-farmstay'),
            ('partner', 'enum', 'Ferry Terminal', 'main_category', 'public_poi-ferry_terminal'),
            ('partner', 'enum', 'Festival & Community', 'core_competency', 'event-festival_n_community'),
            ('partner', 'enum', 'Fine Dining', 'main_cuisine', 'f_n_b-fine_dining'),
            ('partner', 'enum', 'Fire Extinguishers', 'safety_and_hygiene', 'accommodation-fire_extinguisher'),
            ('partner', 'enum', 'Florist', 'main_category', 'shopping_n_retail-florist'),
            ('partner', 'enum', 'Free garage parking', 'general_amenities', 'accommodation-free_garage_parking'),
            ('partner', 'enum', 'Free street parking', 'general_amenities', 'accommodation-free_street_parking'),
            ('partner', 'enum', 'Gas Station', 'main_category', 'public_poi-gas_station'),
            ('partner', 'enum', 'Gastropub & Brewery', 'main_cuisine', 'f_n_b-gastropub_n_brewery'),
            ('partner', 'enum', 'Good for Children', 'facilities_and_services', 'attraction-good_for_children'),
            ('partner', 'enum', 'Good for Children', 'general_amenities', 'accommodation-good_for_children'),
            ('partner', 'enum', 'Good for Groups', 'space_and_services', 'f_n_b-good_for_groups'),
            ('partner', 'enum', 'Good for children', 'general_amenities', 'accommodation-good_for_children'),
            ('partner', 'enum', 'Good for children', 'space_and_services', 'f_n_b-good_for_children'),
            ('partner', 'enum', 'Good for groups', 'general_amenities', 'accommodation-good_for_groups'),
            ('partner', 'enum', 'Government Offices', 'main_category', 'public_poi-government_offices'),
            ('partner', 'enum', 'Halal', 'main_cuisine', 'f_n_b-halal'),
            ('partner', 'enum', 'Hospital', 'main_category', 'public_poi-hospital'),
            ('partner', 'enum', 'Hot Pot', 'main_cuisine', 'f_n_b-hot_pot'),
            ('partner', 'enum', 'Indian Restaurant', 'main_cuisine', 'f_n_b-indian_restaurant'),
            ('partner', 'enum', 'Indoor Entertainment', 'main_category', 'attraction-indoor_entertainment'),
            ('partner', 'enum', 'Inn', 'main_category', 'accommodation-inn'),
            ('partner', 'enum', 'Latin American Restaurant', 'main_cuisine', 'f_n_b-latin_american_restaurant'),
            ('partner', 'enum', 'Live music', 'facilities_and_services', 'attraction-live_music'),
            ('partner', 'enum', 'Live music', 'general_amenities', 'accommodation-live_music'),
            ('partner', 'enum', 'Lodging', 'main_category', 'accommodation-lodging'),
            ('partner', 'enum', 'Mediterranean Restaurant', 'main_cuisine', 'f_n_b-mediterranean_restaurant'),
            ('partner', 'enum', 'Metro Station', 'main_category', 'public_poi-metro_station'),
            ('partner', 'enum', 'Middle Eastern Restaurant', 'main_cuisine', 'f_n_b-middle_eastern_restaurant'),
            ('partner', 'enum', 'Mobile Home Park', 'main_category', 'accommodation-mobile_home_park'),
            ('partner', 'enum', 'Music & Entertainment', 'core_competency', 'event-music_n_entertainment'),
            ('partner', 'enum', 'Natural Feature', 'main_category', 'attraction-natural_feature'),
            ('partner', 'enum', 'Ngoài trời', 'specialty_tags', 'attraction-outdoor'),
            ('partner', 'enum', 'Nhà hàng - Quán ăn', 'facilities_and_services', 'attraction-restaurant_cafe'),
            ('partner', 'enum', 'Nhóm bạn', 'specialty_tags', 'attraction-group'),
            ('partner', 'enum', 'Noodle', 'main_cuisine', 'f_n_b-noodle'),
            ('partner', 'enum', 'Observation Deck', 'main_category', 'attraction-observation_deck'),
            ('partner', 'enum', 'On-call Doctor', 'safety_and_hygiene', 'accommodation-doctor_on_call'),
            ('partner', 'enum', 'Outdoor seating', 'general_amenities', 'accommodation-outdoor_seating'),
            ('partner', 'enum', 'Paid garage parking', 'general_amenities', 'accommodation-paid_garage_parking'),
            ('partner', 'enum', 'Park', 'main_category', 'attraction-park'),
            ('partner', 'enum', 'Parking for Disabled', 'accessibility', 'accommodation-accessible_parking'),
            ('partner', 'enum', 'Phòng y tế', 'facilities_and_services', 'attraction-first_aid_room'),
            ('partner', 'enum', 'Police & Fire Station', 'main_category', 'public_poi-police_and_fire_station'),
            ('partner', 'enum', 'Post Office', 'main_category', 'public_poi-post_office'),
            ('partner', 'enum', 'Private Room', 'facilities_and_ambience', 'spa_n_wellness-private_dining_room_vip'),
            ('partner', 'enum', 'Public Library', 'main_category', 'public_poi-public_library'),
            ('partner', 'enum', 'Restroom', 'facilities_and_services', 'attraction-restroom'),
            ('partner', 'enum', 'Restroom', 'general_amenities', 'accommodation-restroom'),
            ('partner', 'enum', 'Restroom', 'space_and_services', 'f_n_b-restroom'),
            ('partner', 'enum', 'Russian Restaurant', 'main_cuisine', 'f_n_b-russian_restaurant'),
            ('partner', 'enum', 'Sauna', 'facilities_and_ambience', 'spa_n_wellness-sauna'),
            ('partner', 'enum', 'Serves Alcohol', 'space_and_services', 'f_n_b-serves_alcohol'),
            ('partner', 'enum', 'Serves Coffee', 'space_and_services', 'f_n_b-serves_coffee'),
            ('partner', 'enum', 'Serves Dessert', 'space_and_services', 'f_n_b-serves_dessert'),
            ('partner', 'enum', 'Shopping & Retail', 'main_category', 'shopping_n_retail-shopping_n_retail'),
            ('partner', 'enum', 'Southeast Asian Restaurant', 'main_cuisine', 'f_n_b-southeast_asian_restaurant'),
            ('partner', 'enum', 'Sports', 'core_competency', 'event-sports'),
            ('partner', 'enum', 'Stadium', 'main_category', 'attraction-stadium'),
            ('partner', 'enum', 'Steak House', 'main_cuisine', 'f_n_b-steak_house'),
            ('partner', 'enum', 'Swimming Pool', 'business_category', 'spa_n_wellness-swimming_pool'),
            ('partner', 'enum', 'Tanning Studio', 'business_category', 'spa_n_wellness-tanning_studio'),
            ('partner', 'enum', 'Thân thiện với gia đình', 'specialty_tags', 'attraction-family_friendly'),
            ('partner', 'enum', 'Tourist Information', 'main_category', 'public_poi-tourist_information'),
            ('partner', 'enum', 'Town Square', 'main_category', 'public_poi-town_square'),
            ('partner', 'enum', 'Toy Store', 'main_category', 'shopping_n_retail-toy_store'),
            ('partner', 'enum', 'Train Station', 'main_category', 'public_poi-train_station'),
            ('partner', 'enum', 'Transit Station', 'main_category', 'public_poi-transit_station'),
            ('partner', 'enum', 'Transport On-demand', 'business_model', 'transport_on_demand-transport_on_demand'),
            ('partner', 'enum', 'Trong nhà', 'specialty_tags', 'attraction-indoor'),
            ('partner', 'enum', 'Tương tác', 'specialty_tags', 'attraction-interactive'),
            ('partner', 'enum', 'Tủ gửi đồ (Lockers)', 'facilities_and_services', 'attraction-lockers'),
            ('partner', 'enum', 'VIP Suite', 'facilities_and_ambience', 'spa_n_wellness-private_dining_room_vip'),
            ('partner', 'enum', 'Valet parking', 'general_amenities', 'accommodation-valet_parking'),
            ('partner', 'enum', 'Viewpoint', 'main_category', 'attraction-viewpoint'),
            ('partner', 'enum', 'Waterfall / Cave', 'main_category', 'attraction-waterfall_cave'),
            ('partner', 'enum', 'Wheelchair Accessible Entrance', 'accessibility', 'accommodation-wheelchair_accessible_entrance'),
            ('partner', 'enum', 'Wheelchair Accessible Restroom', 'facilities_and_services', 'attraction-wheelchair_accessible_restroom'),
            ('partner', 'enum', 'Wheelchair Ramps', 'accessibility', 'accommodation-wheelchair_path'),
            ('partner', 'enum', 'Wheelchair-accessible elevator', 'accessibility', 'accommodation-wheelchair_accessible_elevator'),
            ('partner', 'enum', 'Wheelchair-accessible entrance', 'facilities_and_services', 'attraction-wheelchair_accessible_entrance'),
            ('partner', 'enum', 'Wheelchair-accessible parking', 'facilities_and_services', 'attraction-wheelchair_accessible_parking'),
            ('partner', 'enum', 'Wheelchair-accessible restroom', 'facilities_and_services', 'attraction-wheelchair_accessible_restroom'),
            ('partner', 'enum', 'Wheelchair-accessible seating', 'accessibility', 'accommodation-wheelchair_accessible_seating'),
            ('partner', 'enum', 'Wi-Fi miễn phí', 'facilities_and_services', 'attraction-free_wi_fi'),
            ('partner', 'enum', 'WiFi', 'on_board_amenities', 'transport_route_base-free_wi_fi')
    ) AS exp_map(source, map_type, enum_map_value, enum_group_code, enum_code)
    LEFT JOIN amenity_map_source AS m
        ON m.source = exp_map.source
       AND m.map_type = exp_map.map_type
       AND m.enum_map_value = exp_map.enum_map_value
       AND m.enum_group_code = exp_map.enum_group_code
       AND m.enum_code = exp_map.enum_code
    WHERE m.enum_map_id IS NULL;
    IF n <> 0 THEN
        RAISE EXCEPTION 'pm_reconcile: thiếu %/122 dòng map partner mới', n;
    END IF;
    IF EXISTS (
        SELECT 1
        FROM amenity_map_source AS m
        WHERE m.is_active
          AND NOT EXISTS (
              SELECT 1 FROM amenity AS a
              WHERE a.enum_group_code = m.enum_group_code
                AND a.enum_code = m.enum_code
          )
          AND NOT EXISTS (
              SELECT 1 FROM business_category AS bc
              WHERE bc.group_code = m.enum_group_code
                AND bc.code = m.enum_code
          )
    ) THEN
        RAISE EXCEPTION 'pm_reconcile: tồn tại dòng map active không trỏ tới amenity hoặc business_category';
    END IF;
    SELECT count(*) INTO n
    FROM pg_trigger AS t
    WHERE NOT t.tgisinternal
      AND t.tgfoid = 'pm_set_updated_at()'::regprocedure
      AND t.tgname IN (
          'amenity_set_updated_at', 'amenity_map_source_set_updated_at', 'policy_set_updated_at',
          'business_sector_set_updated_at', 'business_category_set_updated_at', 'amenity_group_set_updated_at'
      )
      AND t.tgrelid IN (
          'amenity'::regclass, 'amenity_map_source'::regclass, 'policy'::regclass,
          'business_sector'::regclass, 'business_category'::regclass, 'amenity_group'::regclass
      )
      AND (t.tgtype & 2) <> 0
      AND (t.tgtype & 1) <> 0
      AND (t.tgtype & 16) <> 0
      AND (t.tgtype & 4) = 0;
    IF n <> 6 THEN
        RAISE EXCEPTION 'pm_reconcile: cần 6 trigger BEFORE UPDATE, có %', n;
    END IF;
END $$;

COMMIT;
