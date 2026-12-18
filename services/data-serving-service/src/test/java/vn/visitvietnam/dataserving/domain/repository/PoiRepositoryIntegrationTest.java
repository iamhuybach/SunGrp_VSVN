package vn.visitvietnam.dataserving.domain.repository;

import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.transaction.annotation.Transactional;
import vn.visitvietnam.dataserving.TestcontainersConfiguration;
import vn.visitvietnam.dataserving.domain.entity.PoiAmenityId;
import vn.visitvietnam.dataserving.domain.entity.PoiMediaGalleryId;
import vn.visitvietnam.dataserving.domain.entity.PoiMultiLangId;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiAmenity;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiInfo;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiMediaGallery;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiMultiLang;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiReview;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;

@Import(TestcontainersConfiguration.class)
@SpringBootTest
@Transactional
class PoiRepositoryIntegrationTest {

    @Autowired
    private SrvPoiInfoRepository poiInfoRepository;

    @Autowired
    private SrvPoiMultiLangRepository poiMultiLangRepository;

    @Autowired
    private SrvPoiAmenityRepository poiAmenityRepository;

    @Autowired
    private SrvPoiMediaGalleryRepository poiMediaGalleryRepository;

    @Autowired
    private SrvPoiReviewRepository poiReviewRepository;

    @Autowired
    private SrvPoiLegacyIdMapRepository legacyIdMapRepository;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private EntityManager entityManager;

    private static final String TEST_POI_ID = "POI_VN_HAN_001";
    private static final String DESTINATION_ID = "DEST_HANOI";
    private static final String BUSINESS_CATEGORY = "ATTRACTION";

    @BeforeEach
    void setUp() {
        legacyIdMapRepository.deleteAll();
        poiReviewRepository.deleteAll();
        poiMediaGalleryRepository.deleteAll();
        poiAmenityRepository.deleteAll();
        poiMultiLangRepository.deleteAll();
        poiInfoRepository.deleteAll();
    }

    @Test
    @DisplayName("SrvPoiInfoRepository: Lưu và truy vấn POI chính theo ID và Specification")
    void testSrvPoiInfoRepository() {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId(TEST_POI_ID)
                .poiName("Hồ Hoàn Kiếm")
                .sourceName("DATA_POI_PIPELINE")
                .businessSector("TOURISM")
                .businessCategory(BUSINESS_CATEGORY)
                .destinationId(DESTINATION_ID)
                .lat(21.0285)
                .lng(105.8542)
                .operatingStatus("OPERATING")
                .isVerified(true)
                .isRecommended(true)
                .isBookable(false)
                .ratingOverall(new BigDecimal("4.85"))
                .ratingCount(1250)
                .reviewCount(350)
                .createdAt(LocalDateTime.now())
                .updatedAt(LocalDateTime.now())
                .build();

        poiInfoRepository.save(poi);

        Optional<SrvPoiInfo> foundById = poiInfoRepository.findById(TEST_POI_ID);
        assertThat(foundById).isPresent();
        assertThat(foundById.get().getPoiName()).isEqualTo("Hồ Hoàn Kiếm");
        assertThat(foundById.get().getLat()).isEqualTo(21.0285);
        assertThat(foundById.get().getRatingOverall()).isEqualByComparingTo("4.85");

        Specification<SrvPoiInfo> spec = (root, query, cb) ->
                cb.and(
                        cb.equal(root.get("destinationId"), DESTINATION_ID),
                        cb.isTrue(root.get("isRecommended"))
                );
        List<SrvPoiInfo> specResults = poiInfoRepository.findAll(spec);
        assertThat(specResults).hasSize(1);
    }

    @Test
    @DisplayName("SrvPoiMultiLangRepository: Lưu và truy vấn nội dung đa ngôn ngữ với Composite Key (poiId, lang)")
    void testSrvPoiMultiLangRepository() {
        SrvPoiMultiLang viLang = SrvPoiMultiLang.builder()
                .poiId(TEST_POI_ID)
                .lang("vi")
                .description("Trái tim của thủ đô Hà Nội")
                .experience("Đi dạo quanh hồ vào sáng sớm")
                .timeToSpend("1-2 hours")
                .cost("Miễn phí")
                .createdAt(LocalDateTime.now())
                .build();

        SrvPoiMultiLang enLang = SrvPoiMultiLang.builder()
                .poiId(TEST_POI_ID)
                .lang("en")
                .description("The heart of Hanoi capital")
                .experience("Morning walk around the lake")
                .timeToSpend("1-2 hours")
                .cost("Free")
                .createdAt(LocalDateTime.now())
                .build();

        poiMultiLangRepository.saveAll(List.of(viLang, enLang));

        Optional<SrvPoiMultiLang> foundVi = poiMultiLangRepository.findById(
                new PoiMultiLangId(TEST_POI_ID, "vi")
        );
        assertThat(foundVi).isPresent();
        assertThat(foundVi.get().getDescription()).isEqualTo("Trái tim của thủ đô Hà Nội");

        Optional<SrvPoiMultiLang> foundEn = poiMultiLangRepository.findById(
                new PoiMultiLangId(TEST_POI_ID, "en")
        );
        assertThat(foundEn).isPresent();
        assertThat(foundEn.get().getDescription()).isEqualTo("The heart of Hanoi capital");

        List<SrvPoiMultiLang> all = poiMultiLangRepository.findAll();
        assertThat(all).hasSize(2);
    }

    @Test
    @DisplayName("SrvPoiAmenityRepository: Lưu và truy vấn tiện ích với Composite Key 4 trường (D-13)")
    void testSrvPoiAmenityRepository() {
        SrvPoiAmenity amenity1 = SrvPoiAmenity.builder()
                .poiId(TEST_POI_ID)
                .businessSector("attraction")
                .categoryGroup("connectivity")
                .amenityGroup("general")
                .amenity("wifi_free")
                .lang("vi")
                .categoryGroupLabel("Kết nối")
                .amenityGroupLabel("Tiện ích chung")
                .amenityLabel("Wi-Fi miễn phí")
                .createdAt(LocalDateTime.now())
                .build();

        SrvPoiAmenity amenity2 = SrvPoiAmenity.builder()
                .poiId(TEST_POI_ID)
                .businessSector("attraction")
                .categoryGroup("parking")
                .amenityGroup("parking")
                .amenity("motorbike_parking")
                .lang("vi")
                .categoryGroupLabel("Đỗ xe")
                .amenityGroupLabel("Bãi đỗ xe")
                .amenityLabel("Bãi đỗ xe máy")
                .createdAt(LocalDateTime.now())
                .build();

        poiAmenityRepository.saveAll(List.of(amenity1, amenity2));

        Optional<SrvPoiAmenity> found = poiAmenityRepository.findById(
                new PoiAmenityId(TEST_POI_ID, "general", "wifi_free", "vi")
        );
        assertThat(found).isPresent();
        assertThat(found.get().getAmenityLabel()).isEqualTo("Wi-Fi miễn phí");
        assertThat(found.get().getCategoryGroup()).isEqualTo("connectivity");

        List<SrvPoiAmenity> all = poiAmenityRepository.findAll();
        assertThat(all).hasSize(2);
    }

    @Test
    @DisplayName("SrvPoiMediaGalleryRepository: Lưu và truy vấn media")
    void testSrvPoiMediaGalleryRepository() {
        SrvPoiMediaGallery media1 = SrvPoiMediaGallery.builder()
                .mediaId("MED_001")
                .poiId(TEST_POI_ID)
                .displayOrder(2)
                .widthPx(1200)
                .heightPx(800)
                .blobUrl("pois/raw/lake_day.jpg")
                .cdnUrl("https://cdn.example.com/lake_day.jpg")
                .fileId("646979679038773133")
                .blurHash("L6PZfSi_.AyE_3t7t7R**0o#DgR4")
                .mimeType("image/jpeg")
                .isActive(true)
                .isCover(false)
                .createdAt(LocalDateTime.now())
                .build();

        SrvPoiMediaGallery media2 = SrvPoiMediaGallery.builder()
                .mediaId("MED_002")
                .poiId(TEST_POI_ID)
                .displayOrder(1)
                .widthPx(1600)
                .heightPx(900)
                .blobUrl("pois/raw/lake_cover.jpg")
                .cdnUrl("https://cdn.example.com/lake_cover.jpg")
                .fileId("650745105623310604")
                .blurHash("LEHV6nWB2yk8pyo0adR*.7kCMdnj")
                .mimeType("image/jpeg")
                .isActive(true)
                .isCover(true)
                .createdAt(LocalDateTime.now())
                .build();

        poiMediaGalleryRepository.saveAll(List.of(media1, media2));

        Optional<SrvPoiMediaGallery> found = poiMediaGalleryRepository.findById(new PoiMediaGalleryId("MED_002", TEST_POI_ID));
        assertThat(found).isPresent();
        assertThat(found.get().getBlobUrl()).isEqualTo("pois/raw/lake_cover.jpg");
        assertThat(found.get().getCdnUrl()).isEqualTo("https://cdn.example.com/lake_cover.jpg");
        assertThat(found.get().getFileId()).isEqualTo("650745105623310604");
        assertThat(found.get().getBlurHash()).isEqualTo("LEHV6nWB2yk8pyo0adR*.7kCMdnj");
        assertThat(found.get().getWidthPx()).isEqualTo(1600);
        assertThat(found.get().getHeightPx()).isEqualTo(900);
        assertThat(found.get().getMimeType()).isEqualTo("image/jpeg");

        List<SrvPoiMediaGallery> all = poiMediaGalleryRepository.findAll();
        assertThat(all).hasSize(2);
    }

    @Test
    @DisplayName("SrvPoiReviewRepository: Lưu và phân trang truy vấn đánh giá")
    void testSrvPoiReviewRepository() {
        SrvPoiReview review1 = SrvPoiReview.builder()
                .reviewId("REV_001")
                .poiId(TEST_POI_ID)
                .authorName("Nguyen Van A")
                .rating(new BigDecimal("5.00"))
                .ratingCount(100L)
                .title("Tuyệt vời")
                .reviewText("Cảnh quan rất đẹp vào buổi tối.")
                .createdAt(LocalDateTime.now())
                .build();

        SrvPoiReview review2 = SrvPoiReview.builder()
                .reviewId("REV_002")
                .poiId(TEST_POI_ID)
                .authorName("John Doe")
                .rating(new BigDecimal("4.50"))
                .ratingCount(50L)
                .title("Must visit")
                .reviewText("Historical place in the center of Hanoi.")
                .createdAt(LocalDateTime.now())
                .build();

        poiReviewRepository.saveAll(List.of(review1, review2));

        Page<SrvPoiReview> reviewPage = poiReviewRepository.findAll(PageRequest.of(0, 10));

        assertThat(reviewPage.getTotalElements()).isEqualTo(2);
        assertThat(reviewPage.getContent()).extracting(SrvPoiReview::getAuthorName)
                .containsExactlyInAnyOrder("Nguyen Van A", "John Doe");
    }

    @Test
    @DisplayName("Gallery page sorts display_order then media_id and excludes null/blank cdn_url in both content and total")
    void shouldPageGalleryByDisplayOrderThenMediaId() {
        poiMediaGalleryRepository.saveAll(List.of(
                gallery("media-z", 2, false),
                gallery("media-a", null, false),
                gallery("media-m", 1, true),
                gallery("media-c", 0, true),
                galleryWithCdn("media-blob-only", 0, false, null),
                galleryWithCdn("media-blank-cdn", 0, false, "   "),
                galleryWithCdn("media-tab-nl-cdn", 0, false, "\t\n\r"),
                galleryWithCdn("media-nbsp-cdn", 0, false, "\u00A0")
        ));
        poiMediaGalleryRepository.flush();

        Page<SrvPoiMediaGallery> page = poiMediaGalleryRepository.findActivePageByPoiId(TEST_POI_ID, PageRequest.of(0, 10));
        assertThat(page.getTotalElements()).isEqualTo(4);
        assertThat(page.getContent()).extracting(SrvPoiMediaGallery::getMediaId)
                .containsExactly("media-c", "media-m", "media-z", "media-a");
    }

    @Test
    @DisplayName("Features round-robin prefers recommended rows, then rating fallback, and honors rating_source")
    void shouldRoundRobinFeaturesBySectorPriority() {
        poiInfoRepository.saveAll(List.of(
                feature("a-1", "attraction", true, null, null, "partner"),
                feature("a-2", "attraction", false, "4.80", 200, "partner"),
                feature("b-1", "f_n_b", true, null, null, "partner"),
                feature("e-1", "event", false, "4.90", 150, "other"),
                feature("e-low", "event", false, "4.00", 10, "partner"),
                feature("acc-1", "accommodation", true, null, null, "partner"),
                feature("blank-1", "  ", true, null, null, "partner")
        ));
        poiInfoRepository.flush();

        List<String> ids = poiInfoRepository.findFeatureIds(
                "attraction,f_n_b,event", new BigDecimal("4.5"), 100, "", 10, 0);
        assertThat(ids).containsExactly("a-1", "b-1", "e-1", "a-2");
        assertThat(poiInfoRepository.countFeatures("attraction,f_n_b,event", new BigDecimal("4.5"), 100, "")).isEqualTo(4);

        List<String> partnerOnly = poiInfoRepository.findFeatureIds(
                "attraction,f_n_b,event", new BigDecimal("4.5"), 100, "partner", 10, 0);
        assertThat(partnerOnly).containsExactly("a-1", "b-1", "a-2");
    }

    @Test
    @DisplayName("findResolvable chỉ giữ OK có poi_id và không trùng khóa info")
    void legacyMapFindResolvableKeepsOnlyOkAndNewIdPrecedence() {
        poiInfoRepository.save(SrvPoiInfo.builder().poiId("existing").poiName("Keep").build());
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "old", "new-target", "OK");
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "existing", "other", "OK");
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "bad", null, "OK");
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "miss", "new-target", "MISSING_EVIDENCE");
        assertThat(legacyIdMapRepository.findResolvable(List.of("old", "existing", "bad", "miss")))
                .extracting(SrvPoiLegacyIdMapRepositoryCustom.Resolution::legacyPoiId)
                .containsExactly("old");
    }

    @Test
    @DisplayName("trang practical info resolve id cũ, gộp trùng và bỏ dòng đã xóa")
    void practicalInfoPageResolvesLegacyDedupesAndExcludesDeleted() {
        insertPlain("A", "A", null);
        insertPlain("C", "C", null);
        jdbcTemplate.update("INSERT INTO apps.srv_poi_info (poi_id, poi_name, deleted_at) VALUES (?,?,now())", "B", "B");
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "legacy-a", "A", "OK");
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, poi_id, poi_id_status) VALUES (?,?,?)",
                "miss", "C", "MISSING_EVIDENCE");
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice slice = legacyIdMapRepository.findPracticalInfoPage(
                List.of("legacy-a", "A", "B", "C"), null, null, null, false, 10, 0);
        assertThat(slice.rows()).extracting(row -> row.info().getPoiId(), SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow::inputId)
                .containsExactly(
                        org.assertj.core.api.Assertions.tuple("A", "A"),
                        org.assertj.core.api.Assertions.tuple("A", "legacy-a"),
                        org.assertj.core.api.Assertions.tuple("C", "C"));
        assertThat(slice.total()).isEqualTo(3);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice missed = legacyIdMapRepository.findPracticalInfoPage(
                List.of("miss"), null, null, null, false, 10, 0);
        assertThat(missed.rows()).isEmpty();
        assertThat(missed.total()).isZero();
    }

    @Test
    @DisplayName("offset quá cuối trang vẫn trả total")
    void practicalInfoPageReturnsTotalWhenOffsetPastEnd() {
        insertPlain("p1", "One", null);
        insertPlain("p2", "Two", null);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice past = legacyIdMapRepository.findPracticalInfoPage(
                List.of("p1", "p2"), null, null, null, false, 1, 5);
        assertThat(past.rows()).isEmpty();
        assertThat(past.total()).isEqualTo(2);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice none = legacyIdMapRepository.findPracticalInfoPage(
                List.of("absent"), null, null, null, false, 1, 0);
        assertThat(none.rows()).isEmpty();
        assertThat(none.total()).isZero();
    }

    @Test
    @DisplayName("mọi cột sort, cả hai chiều, null cuối rồi poi_id")
    void practicalInfoPageOrdersEverySortColumnBothDirectionsNullsLastThenPoiId() {
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, rating_overall, rating_count) VALUES (?,?,?,?)",
                "a", "Same", new BigDecimal("1.00"), 1);
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, rating_overall, rating_count) VALUES (?,?,?,?)",
                "b", "Same", new BigDecimal("5.00"), 9);
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, rating_overall, rating_count) VALUES (?,?,?,?)",
                "c", null, null, null);
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, rating_overall, rating_count) VALUES (?,?,?,?)",
                "d", "Zebra", new BigDecimal("3.00"), 4);
        List<String> ids = List.of("a", "b", "c", "d");
        assertThat(idsOf(null, false, ids)).containsExactly("a", "b", "c", "d");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.POI_ID, false, ids)).containsExactly("a", "b", "c", "d");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.POI_ID, true, ids)).containsExactly("d", "c", "b", "a");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.POI_NAME, false, ids)).containsExactly("a", "b", "d", "c");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.POI_NAME, true, ids)).containsExactly("d", "a", "b", "c");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.RATING_OVERALL, false, ids)).containsExactly("a", "d", "b", "c");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.RATING_OVERALL, true, ids)).containsExactly("b", "d", "a", "c");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.RATING_COUNT, false, ids)).containsExactly("a", "d", "b", "c");
        assertThat(idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn.RATING_COUNT, true, ids)).containsExactly("b", "d", "a", "c");
    }

    @Test
    @DisplayName("ORDER BY chỉ đến từ hằng SortColumn")
    void practicalInfoPageSqlOrderByComesOnlyFromConstants() {
        java.util.regex.Pattern clause = java.util.regex.Pattern.compile(
                "ORDER BY (i\\.[a-z_]+ (ASC|DESC) NULLS LAST, )?i\\.poi_id ASC, input_id ASC LIMIT :limit OFFSET :offset$");
        for (SrvPoiLegacyIdMapRepositoryImpl.Selection selection : SrvPoiLegacyIdMapRepositoryImpl.Selection.values()) {
            assertThat(clause.matcher(SrvPoiLegacyIdMapRepositoryImpl.DEFAULT_PAGE_SQL.get(selection)).find()).isTrue();
            for (String sql : SrvPoiLegacyIdMapRepositoryImpl.ASC_PAGE_SQL.get(selection).values()) {
                assertThat(clause.matcher(sql).find()).isTrue();
            }
            for (String sql : SrvPoiLegacyIdMapRepositoryImpl.DESC_PAGE_SQL.get(selection).values()) {
                assertThat(clause.matcher(sql).find()).isTrue();
            }
        }
    }

    @Test
    @DisplayName("predicate id dùng khóa chính khi tắt seq scan")
    void idPredicatesUsePrimaryKeyIndexesWhenSeqScanDisabled() {
        jdbcTemplate.execute("SET LOCAL enable_seqscan = off");
        String resolvePlan = explain(SrvPoiLegacyIdMapRepositoryImpl.RESOLVE_SQL, false);
        String countPlan = explain(SrvPoiLegacyIdMapRepositoryImpl.COUNT_SQL.get(
                SrvPoiLegacyIdMapRepositoryImpl.Selection.IDS), true);
        for (String plan : List.of(resolvePlan, countPlan)) {
            assertThat(plan).contains("srv_poi_legacy_id_map_pkey");
            assertThat(plan).contains("srv_poi_info_pkey");
            assertThat(plan).doesNotContainPattern("Seq Scan on srv_poi_(info|legacy_id_map)");
        }
        assertThat(countPlan).containsPattern("(?s)on srv_poi_info i.*(?:Index Cond|Recheck Cond)");
    }

    @Test
    @DisplayName("Truy vấn gallery và cover sử dụng partial index từ srv_poi_tables.pg.sql và không Sort")
    void galleryQueriesUsePartialIndexesWithoutSort() {
        jdbcTemplate.execute("""
                CREATE INDEX IF NOT EXISTS idx_srv_poi_media_gallery_poi_cover
                  ON apps.srv_poi_media_gallery (poi_id, is_cover, display_order, media_id)
                  WHERE deleted_at IS NULL;
                CREATE INDEX IF NOT EXISTS idx_srv_poi_media_gallery_poi_cdn_active
                  ON apps.srv_poi_media_gallery (poi_id, display_order, media_id)
                  WHERE deleted_at IS NULL AND (is_active IS NULL OR is_active = true) AND cdn_url IS NOT NULL;
                """);
        jdbcTemplate.execute("SET LOCAL enable_seqscan = off");
        String pagePlan = String.join("\n", jdbcTemplate.queryForList("""
                EXPLAIN SELECT media_id, poi_id, cdn_url, file_id, blur_hash, width_px, height_px, mime_type, display_order
                FROM apps.srv_poi_media_gallery
                WHERE poi_id = 'p1'
                  AND (is_active IS NULL OR is_active = true)
                  AND deleted_at IS NULL
                  AND cdn_url IS NOT NULL
                  AND btrim(cdn_url, E' \\t\\n\\r\\u00A0') <> ''
                ORDER BY display_order ASC NULLS LAST, media_id ASC
                LIMIT 20
                """, String.class));
        assertThat(pagePlan).contains("idx_srv_poi_media_gallery_poi_cdn_active");
        assertThat(pagePlan).doesNotContain("Sort");

        String coverPlan = String.join("\n", jdbcTemplate.queryForList("""
                EXPLAIN SELECT media_id, poi_id, cdn_url, file_id, blur_hash, width_px, height_px, mime_type
                FROM apps.srv_poi_media_gallery
                WHERE poi_id IN ('p1', 'p2')
                  AND (is_active IS NULL OR is_active = true)
                  AND deleted_at IS NULL
                  AND is_cover = true
                  AND cdn_url IS NOT NULL
                  AND btrim(cdn_url, E' \\t\\n\\r\\u00A0') <> ''
                ORDER BY poi_id, display_order ASC NULLS LAST, media_id ASC
                """, String.class));
        assertThat(coverPlan).containsPattern("idx_srv_poi_media_gallery_poi_(cover|cdn_active)");
        assertThat(coverPlan).doesNotContain("Seq Scan");
    }

    @Test
    @DisplayName("RESOLVE_SQL không đọc lang")
    void resolveSqlDoesNotReadLang() {
        assertThat(SrvPoiLegacyIdMapRepositoryImpl.RESOLVE_SQL).doesNotContainPattern("\\blang\\b");
    }

    @Test
    @DisplayName("cờ from_legacy đúng khi lang map null")
    void practicalInfoPageReturnsLegacyFlagWhenLangIsNull() {
        insertPlain("A", "A", null);
        jdbcTemplate.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, lang, poi_id, poi_id_status) VALUES (?,?,?,?)",
                "legacy-a", null, "A", "OK");
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice slice = legacyIdMapRepository.findPracticalInfoPage(
                List.of("legacy-a", "A"), null, null, null, false, 10, 0);
        assertThat(slice.rows()).extracting(
                SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow::inputId,
                SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow::fromLegacy,
                SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow::legacyLang)
                .containsExactly(
                        org.assertj.core.api.Assertions.tuple("A", false, null),
                        org.assertj.core.api.Assertions.tuple("legacy-a", true, null));
    }

    @Test
    @DisplayName("trang practical info chọn theo tên, bỏ dòng đã xóa")
    void practicalInfoPageSelectsByNameOnly() {
        insertPlain("A", "Cafe One", null);
        jdbcTemplate.update("INSERT INTO apps.srv_poi_info (poi_id, poi_name, deleted_at) VALUES (?,?,now())", "B", "cafe two");
        insertPlain("C", "Tea", null);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice slice = legacyIdMapRepository.findPracticalInfoPage(
                List.of(), null, "CAFE", null, false, 10, 0);
        assertThat(slice.rows()).extracting(row -> row.info().getPoiId()).containsExactly("A");
        assertThat(slice.total()).isEqualTo(1);
    }

    @Test
    @DisplayName("trang practical info hợp ids và tên, gộp trùng")
    void practicalInfoPageUnionsIdsAndName() {
        insertPlain("A", "Cafe One", null);
        insertPlain("C", "Tea", null);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice both = legacyIdMapRepository.findPracticalInfoPage(
                List.of("C"), null, "cafe", null, false, 10, 0);
        assertThat(both.rows()).extracting(row -> row.info().getPoiId()).containsExactly("A", "C");
        assertThat(both.total()).isEqualTo(2);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice overlap = legacyIdMapRepository.findPracticalInfoPage(
                List.of("A"), null, "cafe", null, false, 10, 0);
        assertThat(overlap.rows()).extracting(row -> row.info().getPoiId()).containsExactly("A");
        assertThat(overlap.total()).isEqualTo(1);
    }

    @Test
    @DisplayName("count khi offset quá cuối bind đúng từng selection")
    void practicalInfoPageFallbackCountBindsEverySelection() {
        insertPlain("A", "Cafe One", null);
        insertPlain("C", "Tea", null);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice byId = legacyIdMapRepository.findPracticalInfoPage(
                List.of("A", "C"), null, null, null, false, 1, 5);
        assertThat(byId.rows()).isEmpty();
        assertThat(byId.total()).isEqualTo(2);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice byName = legacyIdMapRepository.findPracticalInfoPage(
                List.of(), null, "cafe", null, false, 1, 5);
        assertThat(byName.rows()).isEmpty();
        assertThat(byName.total()).isEqualTo(1);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice union = legacyIdMapRepository.findPracticalInfoPage(
                List.of("C"), null, "cafe", null, false, 1, 5);
        assertThat(union.rows()).isEmpty();
        assertThat(union.total()).isEqualTo(2);
    }

    @Test
    @DisplayName("không có selector thì trang rỗng")
    void practicalInfoPageWithoutSelectorIsEmpty() {
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice slice = legacyIdMapRepository.findPracticalInfoPage(
                List.of(), null, "  ", null, false, 10, 0);
        assertThat(slice.rows()).isEmpty();
        assertThat(slice.total()).isZero();
    }

    private void insertPlain(String id, String name, String deleted) {
        jdbcTemplate.update("INSERT INTO apps.srv_poi_info (poi_id, poi_name) VALUES (?,?)", id, name);
    }

    private List<String> idsOf(SrvPoiLegacyIdMapRepositoryCustom.SortColumn sort, boolean descending, List<String> ids) {
        return legacyIdMapRepository.findPracticalInfoPage(ids, null, null, sort, descending, 10, 0)
                .rows().stream().map(row -> row.info().getPoiId()).toList();
    }

    private String explain(String sql, boolean withFilters) {
        org.hibernate.query.NativeQuery<?> query = entityManager.createNativeQuery("EXPLAIN " + sql)
                .unwrap(org.hibernate.query.NativeQuery.class);
        query.setParameter("ids", new String[] {"a", "b", "c"}, String[].class);
        if (withFilters) {
            query.setParameter("source", "");
        }
        return String.join("\n", query.getResultList().stream().map(String::valueOf).toList());
    }

    @Test
    @DisplayName("findActiveCoversByPoiIdIn sắp display_order null cuối rồi media_id và bỏ qua cdn_url rỗng")
    void findActiveCoversByPoiIdInOrdersPerPoi() {
        poiInfoRepository.save(SrvPoiInfo.builder().poiId(TEST_POI_ID).build());
        poiMediaGalleryRepository.save(gallery("m1", null, true));
        poiMediaGalleryRepository.save(gallery("m2", 5, true));
        poiMediaGalleryRepository.save(gallery("m0", 1, true));
        poiMediaGalleryRepository.save(gallery("skip", 0, false));
        poiMediaGalleryRepository.save(galleryWithCdn("blank-null", 0, true, null));
        poiMediaGalleryRepository.save(galleryWithCdn("blank-empty", 0, true, ""));
        poiMediaGalleryRepository.save(galleryWithCdn("blank-ws", 0, true, "   "));
        poiMediaGalleryRepository.save(galleryWithCdn("blank-tab", 0, true, "\t\n"));
        poiMediaGalleryRepository.save(galleryWithCdn("blank-nbsp", 0, true, "\u00A0"));
        assertThat(poiMediaGalleryRepository.findActiveCoversByPoiIdIn(List.of(TEST_POI_ID)))
                .extracting(SrvPoiMediaGallery::getMediaId)
                .containsExactly("m0", "m2", "m1");
    }

    @Test
    @DisplayName("findActiveCoversByPoiIdIn chọn cover legacy có cdn_url khi cover node display_order=1 bị rỗng cdn_url")
    void findActiveCoversFallsBackToNullOrderLegacyWhenNodeCoverBlank() {
        poiInfoRepository.save(SrvPoiInfo.builder().poiId(TEST_POI_ID).build());
        poiMediaGalleryRepository.save(galleryWithCdn("node-blank", 1, true, "  "));
        poiMediaGalleryRepository.save(galleryWithCdn("legacy-imaged", null, true, "https://cdn.example.com/legacy.jpg"));
        assertThat(poiMediaGalleryRepository.findActiveCoversByPoiIdIn(List.of(TEST_POI_ID)))
                .extracting(SrvPoiMediaGallery::getMediaId)
                .containsExactly("legacy-imaged");
    }

    private SrvPoiMediaGallery gallery(String mediaId, Integer displayOrder, boolean cover) {
        return galleryWithCdn(mediaId, displayOrder, cover, "https://cdn.example.com/pois/" + mediaId + ".jpg");
    }

    private SrvPoiMediaGallery galleryWithCdn(String mediaId, Integer displayOrder, boolean cover, String cdnUrl) {
        return SrvPoiMediaGallery.builder()
                .mediaId(mediaId)
                .poiId(TEST_POI_ID)
                .displayOrder(displayOrder)
                .blobUrl("pois/" + mediaId + ".jpg")
                .cdnUrl(cdnUrl)
                .fileId("file-" + mediaId)
                .isActive(true)
                .isCover(cover)
                .build();
    }

    @Test
    @DisplayName("Trigger BEFORE UPDATE xóa 6 cột CDN khi blob_url/cover_blob_url/cover_id đổi hoặc về NULL và giữ nguyên khi update cột khác")
    void cdnInvalidationTriggersClearStaleCdnOnBlobChangeAndPreserveOnOtherUpdates() {
        jdbcTemplate.execute("""
                CREATE OR REPLACE FUNCTION apps.fn_srv_poi_info_invalidate_cdn()
                RETURNS trigger AS $$
                BEGIN
                  IF (NEW.cover_blob_url IS DISTINCT FROM OLD.cover_blob_url
                      OR NEW.cover_id IS DISTINCT FROM OLD.cover_id)
                     AND NEW.cover_cdn_url IS NOT DISTINCT FROM OLD.cover_cdn_url THEN
                    NEW.cover_cdn_url := NULL;
                    NEW.cover_file_id := NULL;
                    NEW.cover_blur_hash := NULL;
                    NEW.cover_width_px := NULL;
                    NEW.cover_height_px := NULL;
                    NEW.cover_mime_type := NULL;
                  END IF;
                  RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;
                CREATE OR REPLACE TRIGGER trg_srv_poi_info_invalidate_cdn
                  BEFORE UPDATE ON apps.srv_poi_info
                  FOR EACH ROW EXECUTE FUNCTION apps.fn_srv_poi_info_invalidate_cdn();

                CREATE OR REPLACE FUNCTION apps.fn_srv_poi_media_gallery_invalidate_cdn()
                RETURNS trigger AS $$
                BEGIN
                  IF NEW.blob_url IS DISTINCT FROM OLD.blob_url
                     AND NEW.cdn_url IS NOT DISTINCT FROM OLD.cdn_url THEN
                    NEW.cdn_url := NULL;
                    NEW.file_id := NULL;
                    NEW.blur_hash := NULL;
                    NEW.width_px := NULL;
                    NEW.height_px := NULL;
                    NEW.mime_type := NULL;
                  END IF;
                  RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;
                CREATE OR REPLACE TRIGGER trg_srv_poi_media_gallery_invalidate_cdn
                  BEFORE UPDATE ON apps.srv_poi_media_gallery
                  FOR EACH ROW EXECUTE FUNCTION apps.fn_srv_poi_media_gallery_invalidate_cdn();
                """);
        try {
            jdbcTemplate.update(
                    "INSERT INTO apps.srv_poi_info (poi_id, poi_name, cover_id, cover_blob_url, cover_cdn_url, cover_file_id, cover_blur_hash, cover_width_px, cover_height_px, cover_mime_type) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    "trg-poi", "Old Name", "cov-1", "pois/cov-1.jpg", "https://cdn.example.com/cov-1.jpg", "650745105623310604", "bh1", 100, 100, "image/jpeg");
            jdbcTemplate.update("UPDATE apps.srv_poi_info SET poi_name = ? WHERE poi_id = ?", "New Name", "trg-poi");
            assertThat(jdbcTemplate.queryForObject(
                    "SELECT cover_cdn_url FROM apps.srv_poi_info WHERE poi_id = ?", String.class, "trg-poi"))
                    .isEqualTo("https://cdn.example.com/cov-1.jpg");

            jdbcTemplate.update(
                    "UPDATE apps.srv_poi_info SET cover_id = ?, cover_blob_url = ? WHERE poi_id = ?",
                    "cov-2", "pois/cov-2.jpg", "trg-poi");
            var infoRow = jdbcTemplate.queryForMap(
                    "SELECT cover_cdn_url, cover_file_id, cover_blur_hash, cover_width_px, cover_height_px, cover_mime_type FROM apps.srv_poi_info WHERE poi_id = ?",
                    "trg-poi");
            assertThat(infoRow.values()).containsOnlyNulls();

            jdbcTemplate.update(
                    "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, display_order, blob_url, cdn_url, file_id, blur_hash, width_px, height_px, mime_type) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    "trg-med", "trg-poi", 1, "pois/m1.jpg", "https://cdn.example.com/m1.jpg", "646979679038773133", "bh", 200, 150, "image/webp");
            jdbcTemplate.update("UPDATE apps.srv_poi_media_gallery SET display_order = ? WHERE media_id = ? AND poi_id = ?",
                    2, "trg-med", "trg-poi");
            assertThat(jdbcTemplate.queryForObject(
                    "SELECT cdn_url FROM apps.srv_poi_media_gallery WHERE media_id = ? AND poi_id = ?",
                    String.class, "trg-med", "trg-poi")).isEqualTo("https://cdn.example.com/m1.jpg");

            jdbcTemplate.update("UPDATE apps.srv_poi_media_gallery SET blob_url = NULL WHERE media_id = ? AND poi_id = ?",
                    "trg-med", "trg-poi");
            var medRow = jdbcTemplate.queryForMap(
                    "SELECT cdn_url, file_id, blur_hash, width_px, height_px, mime_type FROM apps.srv_poi_media_gallery WHERE media_id = ? AND poi_id = ?",
                    "trg-med", "trg-poi");
            assertThat(medRow.values()).containsOnlyNulls();
        } finally {
            jdbcTemplate.execute("""
                    DROP TRIGGER IF EXISTS trg_srv_poi_info_invalidate_cdn ON apps.srv_poi_info;
                    DROP FUNCTION IF EXISTS apps.fn_srv_poi_info_invalidate_cdn();
                    DROP TRIGGER IF EXISTS trg_srv_poi_media_gallery_invalidate_cdn ON apps.srv_poi_media_gallery;
                    DROP FUNCTION IF EXISTS apps.fn_srv_poi_media_gallery_invalidate_cdn();
                    """);
        }
    }

    private SrvPoiInfo feature(String poiId, String sector, boolean recommended, String rating, Integer count, String source) {
        return SrvPoiInfo.builder()
                .poiId(poiId)
                .poiName(poiId)
                .sourceName(source)
                .businessSector(sector)
                .isRecommended(recommended)
                .ratingOverall(rating == null ? null : new BigDecimal(rating))
                .ratingCount(count)
                .createdAt(LocalDateTime.now())
                .build();
    }
}
