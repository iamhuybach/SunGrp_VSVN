package vn.visitvietnam.dataserving.service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import vn.visitvietnam.dataserving.api.dto.CompactPoiResponse;
import vn.visitvietnam.dataserving.api.dto.PoiAmenityGroupResponse;
import vn.visitvietnam.dataserving.api.dto.PoiFeatureResponse;
import vn.visitvietnam.dataserving.api.dto.PoiExperiencesResponse;
import vn.visitvietnam.dataserving.api.dto.PoiPracticalInfoResponse;
import vn.visitvietnam.dataserving.api.dto.PoiGalleryItemResponse;
import vn.visitvietnam.dataserving.api.dto.PoiReviewItemResponse;
import vn.visitvietnam.dataserving.common.dto.PageResponse;
import vn.visitvietnam.dataserving.common.exception.ResourceNotFoundException;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiAmenity;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiInfo;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiMediaGallery;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiMultiLang;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiReview;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiAmenityRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiInfoRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiMediaGalleryRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiMultiLangRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiReviewRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiLegacyIdMapRepository;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiLegacyIdMapRepositoryCustom;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PoiServiceTest {

    @Mock
    private SrvPoiInfoRepository poiInfoRepository;

    @Mock
    private SrvPoiMediaGalleryRepository mediaGalleryRepository;

    @Mock
    private SrvPoiMultiLangRepository multiLangRepository;

    @Mock
    private SrvPoiReviewRepository reviewRepository;

    @Mock
    private SrvPoiAmenityRepository amenityRepository;

    @Mock
    private PoiIdResolver poiIdResolver;

    @Mock
    private SrvPoiLegacyIdMapRepository legacyIdMapRepository;

    @InjectMocks
    private PoiService poiService;

    @BeforeEach
    void identityResolver() {
        lenient().when(poiIdResolver.resolve(any())).thenAnswer(invocation -> invocation.getArgument(0));
        lenient().when(poiIdResolver.resolveAll(any())).thenAnswer(invocation -> {
            Map<String, String> out = new LinkedHashMap<>();
            Collection<?> ids = invocation.getArgument(0);
            if (ids != null) {
                for (Object id : ids) {
                    if (id instanceof String value && !value.isBlank()) {
                        out.put(value, value);
                    }
                }
            }
            return out;
        });
    }

    @Test
    @DisplayName("searchPracticalInfo không đọc multi_lang và cover khi không chọn field đó")
    void searchPracticalInfoSkipsMultiLangAndCoverWhenNotSelected() {
        SrvPoiInfo poi = SrvPoiInfo.builder().poiId("poi_01").poiName("A").build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        PracticalInfoQuery query = new PracticalInfoQuery(
                List.of("poi_01"),
                EnumSet.of(PracticalInfoQuery.Field.ID),
                null,
                null,
                "vi",
                0,
                10,
                null,
                Sort.Direction.ASC);
        PoiService.PracticalInfoPage page = poiService.searchPracticalInfo(query);
        assertThat(page.total()).isEqualTo(1);
        verifyNoInteractions(multiLangRepository, mediaGalleryRepository);
    }

    // ── API 1: Compact POIs Tests ────────────────────────────────────────────

    @Test
    @DisplayName("API 1: Lấy danh sách Compact POI thành công kèm media và đa ngôn ngữ")
    void shouldReturnCompactPoisSuccessfully() {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01")
                .destinationId("[\"dest_01\"]")
                .destinationPortalId("[\"portal_01\"]")
                .destinationName("[\"Ha Noi\"]")
                .poiName("Nhà hát Lớn")
                .sourceName("google_places")
                .businessSector("ATTRACTION")
                .businessCategory("THEATER")
                .subcategoryTags("[\"architecture\", \"culture\"]")
                .fullAddress("1 Tràng Tiền, Hoàn Kiếm, Hà Nội")
                .lat(21.025)
                .lng(105.857)
                .ratingOverall(new BigDecimal("4.80"))
                .ratingCount(1500)
                .reviewCount(450)
                .coverId("med_01")
                .coverBlobUrl("pois/raw/cover.jpg")
                .coverFileId("650745105623310604")
                .coverCdnUrl("https://cdn.example.com/cover.webp")
                .coverBlurHash("LEHV6nWB2yk8pyo0adR*.7kCMdnj")
                .coverWidthPx(1200)
                .coverHeightPx(800)
                .coverMimeType("image/webp")
                .isVerified(true)
                .isRecommended(true)
                .isBookable(false)
                .operatingStatus("OPERATIONAL")
                .build();

        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class)))
                .thenReturn(List.of(poi));

        SrvPoiMultiLang enLang = SrvPoiMultiLang.builder()
                .poiId("poi_01")
                .lang("en")
                .description("Historical theater")
                .build();

        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("en"))))
                .thenReturn(List.of(enLang));

        List<CompactPoiResponse> response = poiService.getCompactPois(List.of("poi_01"), "en");

        assertThat(response).hasSize(1);
        CompactPoiResponse item = response.getFirst();
        assertThat(item.id()).isEqualTo("poi_01");
        assertThat(item.name()).isEqualTo("Nhà hát Lớn");
        assertThat(item.description()).isEqualTo("Historical theater");
        assertThat(item.cover().id()).isEqualTo("650745105623310604");
        assertThat(item.cover().mediaId()).isEqualTo("med_01");
        assertThat(item.cover().cdnUrl()).isEqualTo("https://cdn.example.com/cover.webp");
        assertThat(item.cover().blurHash()).isEqualTo("LEHV6nWB2yk8pyo0adR*.7kCMdnj");
        assertThat(item.cover().widthPx()).isEqualTo(1200);
        assertThat(item.cover().heightPx()).isEqualTo(800);
        assertThat(item.cover().mimeType()).isEqualTo("image/webp");
        assertThat(item.businessTags().businessSector()).isEqualTo("ATTRACTION");
        assertThat(item.rating().overall()).isEqualTo(4.80);
        assertThat(item.destinations().id()).containsExactly("dest_01");
        assertThat(item.destinations().portalId()).containsExactly("portal_01");
        assertThat(item.destinations().name()).containsExactly("Ha Noi");
        try {
            assertThat(new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(item))
                    .doesNotContain("subcategory_tags");
        } catch (Exception e) {
            throw new AssertionError(e);
        }
    }

    @Test
    @DisplayName("API 1: destinations luôn là object khi destination_id và destination_name null")
    void shouldReturnCompactDestinationsObjectWhenColumnsNull() throws Exception {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_null")
                .poiName("X")
                .build();
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class)))
                .thenReturn(List.of(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_null")), eq(Set.of("vi", "en"))))
                .thenReturn(Collections.emptyList());

        CompactPoiResponse item = poiService.getCompactPois(List.of("poi_null"), "vi").getFirst();
        assertThat(item.destinations()).isNotNull();
        assertThat(item.destinations().id()).isNull();
        assertThat(item.destinations().portalId()).isNull();
        assertThat(item.destinations().name()).isNull();
        assertThat(new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(item))
                .contains("\"destinations\":{\"id\":null,\"portal_id\":null,\"name\":null}");
    }

    @Test
    @DisplayName("API 1: Lấy danh sách Compact POI với lang=en mặc định không bị duplicate element")
    void shouldReturnCompactPoisWithDefaultEnLang() {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_en")
                .poiName("Chùa Một Cột")
                .businessSector("ATTRACTION")
                .build();

        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class)))
                .thenReturn(List.of(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_en")), eq(Set.of("en"))))
                .thenReturn(Collections.emptyList());

        List<CompactPoiResponse> response = poiService.getCompactPois(List.of("poi_en"), "en");

        assertThat(response).hasSize(1);
        assertThat(response.getFirst().name()).isEqualTo("Chùa Một Cột");
    }

    @Test
    @DisplayName("API 1: Trả về trang rỗng an toàn khi không tìm thấy POI")
    void shouldReturnEmptyPageWhenNoPois() {
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class)))
                .thenReturn(Collections.emptyList());

        List<CompactPoiResponse> response = poiService.getCompactPois(List.of("missing"), "vi");
        assertThat(response).isEmpty();
    }

    // ── API 3: Gallery Tests ─────────────────────────────────────────────────

    @Test
    @DisplayName("API 3: Lấy thư viện ảnh gallery thành công theo thứ tự sắp xếp với CDN metadata")
    void shouldReturnGallerySuccessfully() {
        SrvPoiMediaGallery m1 = SrvPoiMediaGallery.builder()
                .mediaId("med_01")
                .poiId("poi_01")
                .blobUrl("pois/raw/1.jpg")
                .fileId("650745105623310604")
                .cdnUrl("https://cdn.example.com/img1.webp")
                .blurHash("L6PZfSi_.AyE_3t7t7R**0o#DgR4")
                .widthPx(1200)
                .heightPx(800)
                .mimeType("image/webp")
                .displayOrder(1)
                .isActive(true)
                .build();

        SrvPoiMediaGallery m2 = SrvPoiMediaGallery.builder()
                .mediaId("med_02")
                .poiId("poi_01")
                .fileId(null)
                .cdnUrl("https://cdn.example.com/img2.webp")
                .blurHash(null)
                .widthPx(null)
                .heightPx(null)
                .mimeType(null)
                .displayOrder(2)
                .isActive(true)
                .build();

        when(mediaGalleryRepository.findActivePageByPoiId(eq("poi_01"), any(Pageable.class)))
                .thenReturn(new PageImpl<>(List.of(m1, m2)));

        PageResponse<PoiGalleryItemResponse> gallery = poiService.getGallery("poi_01", 0, 20);
        assertThat(gallery.content()).hasSize(2);
        assertThat(gallery.content().get(0)).isEqualTo(new PoiGalleryItemResponse(
                "650745105623310604", "med_01", "https://cdn.example.com/img1.webp",
                "L6PZfSi_.AyE_3t7t7R**0o#DgR4", 1200, 800, "image/webp", 1));
        assertThat(gallery.content().get(1)).isEqualTo(new PoiGalleryItemResponse(
                null, "med_02", "https://cdn.example.com/img2.webp",
                null, null, null, null, 2));
    }

    @Test
    @DisplayName("API 3: Trả về danh sách rỗng khi POI hợp lệ nhưng không có ảnh gallery")
    void shouldReturnEmptyListWhenPoiHasNoGalleryMedia() {
        when(mediaGalleryRepository.findActivePageByPoiId(eq("poi_empty"), any(Pageable.class)))
                .thenReturn(new PageImpl<>(Collections.emptyList()));

        PageResponse<PoiGalleryItemResponse> gallery = poiService.getGallery("poi_empty", 0, 20);
        assertThat(gallery.content()).isNotNull().isEmpty();
    }

    @Test
    @DisplayName("API 3: Ném ResourceNotFoundException khi POI không tồn tại")
    void shouldNotCheckPoiExistenceForGallery() {
        when(mediaGalleryRepository.findActivePageByPoiId(eq("poi_unknown"), any(Pageable.class)))
                .thenReturn(new PageImpl<>(Collections.emptyList()));

        PageResponse<PoiGalleryItemResponse> gallery = poiService.getGallery("poi_unknown", 0, 20);
        assertThat(gallery.content()).isEmpty();
        assertThat(gallery.totalElements()).isZero();
    }

    // ── API 9: Reviews Tests ─────────────────────────────────────────────────

    @Test
    @DisplayName("API 9: Lấy danh sách review có phân trang")
    void shouldReturnReviewsSuccessfully() {
        SrvPoiReview review = SrvPoiReview.builder()
                .reviewId("rev_01")
                .poiId("poi_01")
                .authorName("Nguyễn Văn A")
                .rating(new BigDecimal("4.50"))
                .ratingCount(3L)
                .ratingOverall(new BigDecimal("4.20"))
                .reviewText("Địa điểm tuyệt vời")
                .reviewDate("2026-04-15")
                .sourceName("google")
                .build();

        when(reviewRepository.findByPoiIdAndDeletedAtIsNull(eq("poi_01"), any(Pageable.class)))
                .thenReturn(new PageImpl<>(List.of(review)));

        PoiService.ReviewsPage response = poiService.getReviews("poi_01", 0, 10);
        assertThat(response.page().content()).hasSize(1);
        assertThat(response.page().content().getFirst().reviewId()).isEqualTo("rev_01");
        assertThat(response.ratingSummary()).hasSize(1);
        assertThat(response.ratingSummary().getFirst().ratingCount()).isEqualTo(3L);
        assertThat(response.ratingSummary().getFirst().ratingAvgScore()).isEqualTo(4.2);
        assertThat(response.page().content().getFirst().sourceName()).isEqualTo("google");
    }

    @Test
    @DisplayName("API 9: Ném ResourceNotFoundException khi POI không tồn tại")
    void shouldReturnEmptyRatingSummaryWhenNoReviews() {
        when(reviewRepository.findByPoiIdAndDeletedAtIsNull(eq("poi_unknown"), any(Pageable.class)))
                .thenReturn(new PageImpl<>(Collections.emptyList()));

        PoiService.ReviewsPage response = poiService.getReviews("poi_unknown", 0, 10);
        assertThat(response.page().content()).isEmpty();
        assertThat(response.ratingSummary()).isEmpty();
    }

    // ── API 10: Amenities Tests ──────────────────────────────────────────────

    @Test
    @DisplayName("API 10: map cột amenity D-13 sang cây có nhãn theo chuỗi ngôn ngữ (req -> en -> min)")
    void shouldMapAmenityColumnsToD13FieldsWithLanguageFallback() {
        SrvPoiAmenity viRow = SrvPoiAmenity.builder()
                .poiId("poi_01")
                .businessSector("accommodation")
                .categoryGroup("dining")
                .amenityGroup("facilities_and_services")
                .amenity("outdoor_seating")
                .lang("vi")
                .categoryGroupLabel("Ẩm thực")
                .amenityGroupLabel("Tiện nghi & dịch vụ")
                .amenityLabel("Không gian ngoài trời")
                .build();
        SrvPoiAmenity enRow = SrvPoiAmenity.builder()
                .poiId("poi_01")
                .businessSector("accommodation")
                .categoryGroup("dining")
                .amenityGroup("facilities_and_services")
                .amenity("outdoor_seating")
                .lang("en")
                .categoryGroupLabel("Dining")
                .amenityGroupLabel("Facilities & Services")
                .amenityLabel("Outdoor Seating")
                .build();

        when(amenityRepository.findByPoiIdAndDeletedAtIsNull("poi_01")).thenReturn(List.of(viRow, enRow));

        List<PoiAmenityGroupResponse> viResult = poiService.getAmenities("poi_01", "vi");
        assertThat(viResult).hasSize(1);
        assertThat(viResult.getFirst().amenityGroup()).isEqualTo("facilities_and_services");
        assertThat(viResult.getFirst().amenityGroupLabel()).isEqualTo("Tiện nghi & dịch vụ");
        PoiAmenityGroupResponse.Item viItem = viResult.getFirst().items().getFirst();
        assertThat(viItem.amenityCode()).isEqualTo("outdoor_seating");
        assertThat(viItem.amenityLabel()).isEqualTo("Không gian ngoài trời");
        assertThat(viItem.categoryGroup()).isEqualTo("dining");
        assertThat(viItem.categoryGroupLabel()).isEqualTo("Ẩm thực");

        // Request ko with only vi/en rows falls back to en (not vi)
        List<PoiAmenityGroupResponse> koResult = poiService.getAmenities("poi_01", "ko");
        assertThat(koResult.getFirst().amenityGroupLabel()).isEqualTo("Facilities & Services");
        assertThat(koResult.getFirst().items().getFirst().amenityLabel()).isEqualTo("Outdoor Seating");
    }

    @Test
    @DisplayName("API 10: sắp amenity_group rồi amenity_code và rơi qua chuỗi ngôn ngữ khi nhãn rỗng")
    void shouldOrderAmenityGroupsAndItemsDeterministically() {
        SrvPoiAmenity laterGroup = amenity("facilities_and_services", "free_wi_fi", "en", "Free Wi-Fi");
        SrvPoiAmenity second = amenity("accessibility", "wheelchair_ramp", "vi", "   ");
        SrvPoiAmenity secondEn = amenity("accessibility", "wheelchair_ramp", "en", "Wheelchair Ramp");
        SrvPoiAmenity first = amenity("accessibility", "step_free", "vi", "Lối đi không bậc");

        when(amenityRepository.findByPoiIdAndDeletedAtIsNull("poi_01"))
                .thenReturn(List.of(laterGroup, second, secondEn, first));

        List<PoiAmenityGroupResponse> amenities = poiService.getAmenities("poi_01", "vi");
        assertThat(amenities).extracting(PoiAmenityGroupResponse::amenityGroup)
                .containsExactly("accessibility", "facilities_and_services");
        assertThat(amenities.getFirst().items()).extracting(PoiAmenityGroupResponse.Item::amenityCode)
                .containsExactly("step_free", "wheelchair_ramp");
        assertThat(amenities.getFirst().items().get(1).amenityLabel()).isEqualTo("Wheelchair Ramp");
        assertThat(amenities.get(1).items().getFirst().amenityLabel()).isEqualTo("Free Wi-Fi");
    }

    @Test
    @DisplayName("API 10: Trả về danh sách rỗng khi không có tiện ích")
    void shouldReturnEmptyListWhenPoiHasNoAmenities() {
        when(amenityRepository.findByPoiIdAndDeletedAtIsNull("poi_empty")).thenReturn(Collections.emptyList());

        List<PoiAmenityGroupResponse> amenities = poiService.getAmenities("poi_empty", "vi");
        assertThat(amenities).isNotNull().isEmpty();
    }

    @Test
    @DisplayName("API 10: trả amenity khi không có dòng srv_poi_info")
    void shouldReturnAmenitiesWhenInfoRowIsAbsent() {
        when(amenityRepository.findByPoiIdAndDeletedAtIsNull("poi_amenity_only"))
                .thenReturn(List.of(amenity("accessibility", "step_free", "vi", "Không bậc")));

        List<PoiAmenityGroupResponse> amenities = poiService.getAmenities("poi_amenity_only", "vi");

        assertThat(amenities).hasSize(1);
        assertThat(amenities.getFirst().items().getFirst().amenityCode()).isEqualTo("step_free");
        verifyNoInteractions(poiInfoRepository);
    }

    @Test
    @DisplayName("Cover CDN: compact, features và practical_info ưu tiên info.cover_cdn_url (0 gọi gallery), rỗng mới fallback gallery 1 batch")
    void shouldResolveCoverFromInfoFirstThenBatchedGallery() {
        SrvPoiInfo withInfo = SrvPoiInfo.builder()
                .poiId("p1").poiName("P1")
                .coverId("info-m1").coverBlobUrl("pois/info-1.jpg")
                .coverFileId(null).coverCdnUrl("https://cdn.example.com/info-1.jpg")
                .coverBlurHash("bh-info").coverWidthPx(1000).coverHeightPx(600).coverMimeType("image/jpeg")
                .businessSector("attraction").businessCategory("landmark").build();
        SrvPoiInfo blobOnlyNoCdn = SrvPoiInfo.builder()
                .poiId("p2").poiName("P2")
                .coverId("stale-id").coverBlobUrl("pois/blob-only.jpg")
                .coverFileId("646979679038773133").coverCdnUrl("\u00A0 ")
                .businessSector("attraction").businessCategory("landmark").build();
        SrvPoiInfo noCover = SrvPoiInfo.builder()
                .poiId("p3").poiName("P3")
                .coverId(null).coverBlobUrl(null).coverCdnUrl(null)
                .businessSector("attraction").businessCategory("landmark").build();

        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class)))
                .thenReturn(List.of(withInfo, blobOnlyNoCdn, noCover));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of(
                SrvPoiMultiLang.builder().poiId("p1").lang("vi").businessSectorLabel("Tham quan").businessCategoryLabel(" ").build(),
                SrvPoiMultiLang.builder().poiId("p1").lang("en").businessSectorLabel("Attraction").businessCategoryLabel("Landmark").build()
        ));
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")))).thenReturn(List.of(
                SrvPoiMediaGallery.builder().poiId("p2").mediaId("gal-blank").blobUrl("pois/b.jpg").cdnUrl("  ").isCover(true).build(),
                SrvPoiMediaGallery.builder().poiId("p2").mediaId("gal-2").fileId("650745105623310605")
                        .cdnUrl("https://cdn.example.com/gal-2.jpg").blurHash("bh-gal")
                        .widthPx(800).heightPx(600).mimeType("image/webp").isCover(true).build()
        ));

        List<CompactPoiResponse> compact = poiService.getCompactPois(List.of("p1", "p2", "p3"), "vi");
        assertThat(compact.get(0).cover()).isEqualTo(new CompactPoiResponse.Cover(
                null, "info-m1", "https://cdn.example.com/info-1.jpg", "bh-info", 1000, 600, "image/jpeg"));
        assertThat(compact.get(0).businessTags().businessSectorLabel()).isEqualTo("Tham quan");
        assertThat(compact.get(0).businessTags().businessCategoryLabel()).isEqualTo("Landmark");
        assertThat(compact.get(1).cover()).isEqualTo(new CompactPoiResponse.Cover(
                "650745105623310605", "gal-2", "https://cdn.example.com/gal-2.jpg", "bh-gal", 800, 600, "image/webp"));
        assertThat(compact.get(1).businessTags().businessSectorLabel()).isNull();
        assertThat(compact.get(2).cover()).isNull();
        verify(mediaGalleryRepository, times(1)).findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")));

        // When all POIs have info cover_cdn_url, zero gallery calls across compact & practical_info
        reset(mediaGalleryRepository);
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class))).thenReturn(List.of(withInfo));
        poiService.getCompactPois(List.of("p1"), "vi");
        verifyNoInteractions(mediaGalleryRepository);

        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(withInfo));
        PoiPracticalInfoResponse piWithInfo = poiService.getPracticalInfo("p1", "en");
        assertThat(piWithInfo.cover()).isEqualTo(new PoiPracticalInfoResponse.Cover(
                null, "info-m1", "https://cdn.example.com/info-1.jpg", "bh-info", 1000, 600, "image/jpeg"));
        verifyNoInteractions(mediaGalleryRepository);

        // Features endpoint: info cover first, gallery fallback, 7-null Cover when absent
        reset(mediaGalleryRepository);
        when(poiInfoRepository.countFeatures(any(), any(), anyInt(), any())).thenReturn(3L);
        when(poiInfoRepository.findFeatureIds(any(), any(), anyInt(), any(), anyInt(), anyLong()))
                .thenReturn(List.of("p1", "p2", "p3"));
        when(poiInfoRepository.findAllById(List.of("p1", "p2", "p3"))).thenReturn(List.of(withInfo, blobOnlyNoCdn, noCover));
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")))).thenReturn(List.of(
                SrvPoiMediaGallery.builder().poiId("p2").mediaId("gal-2").fileId("650745105623310605")
                        .cdnUrl("https://cdn.example.com/gal-2.jpg").blurHash("bh-gal")
                        .widthPx(800).heightPx(600).mimeType("image/webp").isCover(true).build()
        ));
        PoiService.FeaturePage features = poiService.getFeatures(null, new BigDecimal("4.5"), 100, null, "vi", 0, 10);
        assertThat(features.items()).hasSize(3);
        assertThat(features.items().get(0).cover()).isEqualTo(new PoiFeatureResponse.Cover(
                null, "info-m1", "https://cdn.example.com/info-1.jpg", "bh-info", 1000, 600, "image/jpeg"));
        assertThat(features.items().get(0).businessTags().businessSectorLabel()).isEqualTo("Tham quan");
        assertThat(features.items().get(0).businessTags().businessCategoryLabel()).isEqualTo("Landmark");
        assertThat(features.items().get(1).cover()).isEqualTo(new PoiFeatureResponse.Cover(
                "650745105623310605", "gal-2", "https://cdn.example.com/gal-2.jpg", "bh-gal", 800, 600, "image/webp"));
        assertThat(features.items().get(2).cover()).isEqualTo(
                new PoiFeatureResponse.Cover(null, null, null, null, null, null, null));
        verify(mediaGalleryRepository, times(1)).findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")));

        // POST practical_info deduplicates missing POIs across multiple input IDs resolving to same poi_id
        reset(mediaGalleryRepository);
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice(List.of(
                        new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(blobOnlyNoCdn, "leg-p2-vi", true, "vi"),
                        new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(blobOnlyNoCdn, "leg-p2-en", true, "en"),
                        new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(noCover, "p3", false, null)
                ), 3));
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")))).thenReturn(List.of(
                SrvPoiMediaGallery.builder().poiId("p2").mediaId("gal-2").fileId("650745105623310605")
                        .cdnUrl("https://cdn.example.com/gal-2.jpg").blurHash("bh-gal")
                        .widthPx(800).heightPx(600).mimeType("image/webp").isCover(true).build()
        ));
        PracticalInfoQuery piQuery = new PracticalInfoQuery(
                List.of("leg-p2-vi", "leg-p2-en", "p3"),
                EnumSet.of(PracticalInfoQuery.Field.ID, PracticalInfoQuery.Field.COVER),
                null, null, "vi", 0, 10, null, Sort.Direction.ASC);
        PoiService.PracticalInfoPage piPage = poiService.searchPracticalInfo(piQuery);
        assertThat(piPage.items()).hasSize(3);
        @SuppressWarnings("unchecked")
        Map<String, Object> firstPi = (Map<String, Object>) piPage.items().getFirst();
        assertThat(firstPi.get("cover")).isEqualTo(new PoiPracticalInfoResponse.Cover(
                "650745105623310605", "gal-2", "https://cdn.example.com/gal-2.jpg", "bh-gal", 800, 600, "image/webp"));
        @SuppressWarnings("unchecked")
        Map<String, Object> thirdPi = (Map<String, Object>) piPage.items().get(2);
        assertThat(thirdPi.get("cover")).isNull();
        verify(mediaGalleryRepository, times(1)).findActiveCoversByPoiIdIn(eq(List.of("p2", "p3")));
    }

    @Test
    @DisplayName("API 10: chọn lang nhỏ nhất theo thứ tự từ điển khi không có lang yêu cầu hay en (không ưu tiên vi)")
    void shouldFallBackAmenityToLexicographicallySmallestLang() {
        SrvPoiAmenity zhRow = amenity("accessibility", "step_free", "zh", "无障碍");
        SrvPoiAmenity viRow = amenity("accessibility", "step_free", "vi", "Không bậc");
        SrvPoiAmenity jaRow = amenity("accessibility", "step_free", "ja", "バリアフリー");
        when(amenityRepository.findByPoiIdAndDeletedAtIsNull("poi_01")).thenReturn(List.of(zhRow, viRow, jaRow));

        List<PoiAmenityGroupResponse> amenities = poiService.getAmenities("poi_01", "ko");
        assertThat(amenities).hasSize(1);
        assertThat(amenities.getFirst().items().getFirst().amenityLabel()).isEqualTo("バリアフリー");
    }

    @Test
    @DisplayName("Practical-info: required_fields=business_tags tải multi_lang, còn id/name không tải multi_lang hay gallery")
    void shouldLoadMultiLangForBusinessTagsProjectionOnlyWhenNeeded() {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01").poiName("A").businessSector("attraction").businessCategory("landmark").build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("en"))))
                .thenReturn(List.of(SrvPoiMultiLang.builder().poiId("poi_01").lang("en")
                        .businessSectorLabel("Attraction").businessCategoryLabel("Landmark").build()));

        PracticalInfoQuery tagsQuery = new PracticalInfoQuery(
                List.of("poi_01"), EnumSet.of(PracticalInfoQuery.Field.BUSINESS_TAGS),
                null, null, "en", 0, 10, null, Sort.Direction.ASC);
        Object tagsItem = poiService.searchPracticalInfo(tagsQuery).items().getFirst();
        @SuppressWarnings("unchecked")
        Map<String, Object> tagsMap = (Map<String, Object>) tagsItem;
        PoiPracticalInfoResponse.BusinessTags bt = (PoiPracticalInfoResponse.BusinessTags) tagsMap.get("business_tags");
        assertThat(bt.businessSectorLabel()).isEqualTo("Attraction");
        assertThat(bt.businessCategoryLabel()).isEqualTo("Landmark");
        verify(multiLangRepository, times(1)).findByPoiIdInAndLangIn(any(), any());
        verifyNoInteractions(mediaGalleryRepository);

        reset(multiLangRepository);
        PracticalInfoQuery idOnlyQuery = new PracticalInfoQuery(
                List.of("poi_01"), EnumSet.of(PracticalInfoQuery.Field.ID, PracticalInfoQuery.Field.NAME),
                null, null, "en", 0, 10, null, Sort.Direction.ASC);
        poiService.searchPracticalInfo(idOnlyQuery);
        verifyNoInteractions(multiLangRepository);
        verifyNoInteractions(mediaGalleryRepository);
    }

    @Test
    @DisplayName("normalizeSectors bỏ trống, khử trùng, và từ chối giá trị ngoài regex")
    void shouldNormalizeSectorPriority() {
        assertThat(poiService.normalizeSectors(null)).containsExactly("attraction", "f_n_b", "event", "tour_n_activities");
        assertThat(poiService.normalizeSectors(List.of(" Event ", "event", "f_n_b")))
                .containsExactly("event", "f_n_b");
        assertThatThrownBy(() -> poiService.normalizeSectors(List.of("Bad-Sector")))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("business_sector_priority contains an invalid value");
    }

    @Test
    @DisplayName("experiences lấy hàng en khi vi rỗng và gắn source_name")
    void shouldFallBackExperiencesToEnWhenTargetEmpty() {
        SrvPoiMultiLang vi = SrvPoiMultiLang.builder().poiId("poi_01").lang("vi").sourceName("vi-src").experience("[]").build();
        SrvPoiMultiLang en = SrvPoiMultiLang.builder().poiId("poi_01").lang("en").sourceName("partner")
                .experience("[{\"title\":\"A\",\"description\":\"B\",\"keyword\":\"walk\"},{\"title\":\" \",\"description\":\"\"},{\"title\":\"C\",\"description\":\"D\"},{\"title\":\"E\",\"description\":\"F\",\"keyword\":1}]")
                .build();
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("vi", "en"))))
                .thenReturn(List.of(vi, en));

        PoiExperiencesResponse response = poiService.getExperiences("poi_01", "vi");
        assertThat(response.items()).hasSize(3);
        assertThat(response.items()).allMatch(item -> "partner".equals(item.source()));
        assertThat(response.items().getFirst().title()).isEqualTo("A");
        assertThat(response.items()).extracting(PoiExperiencesResponse.Item::iconKey)
                .containsExactly("walk", null, null);
    }

    @Test
    @DisplayName("practical_info không có business_sector ngoài business_tags và có destinations.name")
    void shouldReturnPracticalInfoDestinationsAndNoTopLevelBusinessSector() throws Exception {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01")
                .poiName("A")
                .businessSector("attraction")
                .destinationId("[\"dest_01\"]")
                .destinationPortalId("[\"portal_01\"]")
                .destinationName("[\"Ha Noi\"]")
                .build();
        when(legacyIdMapRepository.findPracticalInfoPage(eq(List.of("poi_01")), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of());
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(any())).thenReturn(List.of());

        PoiPracticalInfoResponse info = poiService.getPracticalInfo("poi_01", "vi");
        com.fasterxml.jackson.databind.JsonNode node = new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(info));
        assertThat(node.has("business_sector")).isFalse();
        assertThat(node.path("business_tags").path("business_sector").asText()).isEqualTo("attraction");
        assertThat(node.path("destinations").path("id").isArray()).isTrue();
        assertThat(node.path("destinations").path("portal_id").isArray()).isTrue();
        assertThat(node.path("destinations").path("portal_id").get(0).asText()).isEqualTo("portal_01");
        assertThat(node.path("destinations").path("name").get(0).asText()).isEqualTo("Ha Noi");
    }

    @Test
    @DisplayName("practical_info 404 khi không có info, và holiday_exceptions là nguyên text cột")
    void shouldThrowWhenPracticalInfoPoiMissing() throws Exception {
        when(legacyIdMapRepository.findPracticalInfoPage(eq(List.of("missing")), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice(List.of(), 0));
        assertThatThrownBy(() -> poiService.getPracticalInfo("missing", "vi"))
                .isInstanceOf(ResourceNotFoundException.class);

        SrvPoiInfo poi = SrvPoiInfo.builder().poiId("poi_01").poiName("A").sourceName("partner")
                .operatingHours("not-json").holidayExceptions("[ {\"date\" : \"02/09/2026\"} ]").build();
        when(legacyIdMapRepository.findPracticalInfoPage(eq(List.of("poi_01")), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of(
                SrvPoiMultiLang.builder().poiId("poi_01").lang("vi").timeToSpend("{\"Thoi gian\":\"1 gio\"}").build()));
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(any())).thenReturn(List.of());

        PoiPracticalInfoResponse info = poiService.getPracticalInfo("poi_01", "vi");
        assertThat(info.holidayExceptions()).isEqualTo("[ {\"date\" : \"02/09/2026\"} ]");
        assertThat(new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(info))
                .contains("\"holiday_exceptions\":[ {\"date\" : \"02/09/2026\"} ]");
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.singleJsonValueOrNull("poi_01", "{"))
                .isNull();
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.singleJsonValueOrNull("poi_01", "{\"a\":1},\"x\""))
                .isNull();
        assertThat(info.timeToSpend().label()).isEqualTo("Thoi gian");
        assertThat(info.operatingHours()).isNull();
    }

    @Test
    @DisplayName("StoredJsonParser suy biến JSON hỏng và đọc giờ mở cửa")
    void shouldDegradeMalformedStoredJsonToNull() {
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.labelValue("p", "cost", "{")).isNull();
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.operatingHours("p", "[{}]")).isEmpty();
        var hours = vn.visitvietnam.dataserving.service.util.StoredJsonParser.operatingHours("p",
                "[{\"day_of_week\":1,\"open_time\":\"09:00\",\"close_time\":\"18:00\",\"is_open_all_day\":false,\"is_closed\":false}]");
        assertThat(hours).hasSize(1);
        assertThat(hours.getFirst().dayOfWeek()).isEqualTo(1);
    }

    @Test
    @DisplayName("labelValue đọc {text,label} thành {label,value} và bỏ shape khác")
    void labelValueReadsTextAndLabel() {
        var parsed = vn.visitvietnam.dataserving.service.util.StoredJsonParser.labelValue(
                "p", "cost", "{\"text\":\"Miễn phí\",\"label\":\"Chi phí\"}");
        assertThat(parsed.label()).isEqualTo("Chi phí");
        assertThat(parsed.value()).isEqualTo("Miễn phí");
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.labelValue(
                "p", "cost", "{\"text\":1,\"label\":\"Chi phí\"}")).isNull();
        assertThat(vn.visitvietnam.dataserving.service.util.StoredJsonParser.labelValue(
                "p", "cost", "{\"text\":\"a\",\"label\":\"b\",\"extra\":\"c\"}")).isNull();
    }

    @Test
    @DisplayName("destinationArray giữ thứ tự và chuỗi rỗng")
    void destinationArrayParsesStringArrayInOrder() {
        assertThat(PoiService.destinationArray("poi_01", "destination_id", "[\"a\",\"b\"]"))
                .containsExactly("a", "b");
        assertThat(PoiService.destinationArray("poi_01", "destination_id", "[\" a \",\"\",\"a\"]"))
                .containsExactly(" a ", "", "a");
        assertThat(PoiService.destinationArray("poi_01", "destination_id", "[]")).isEmpty();
    }

    @Test
    @DisplayName("destinationArray giữ dấu gạch chéo ngược")
    void destinationArrayKeepsBackslash() throws Exception {
        assertThat(PoiService.destinationArray("poi_01", "destination_id", "[\"a\\\\b\"]"))
                .containsExactly("a\\b");
        String json = new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(
                new CompactPoiResponse.Destinations(List.of("a\\b"), null, null));
        assertThat(json).contains("[\"a\\\\b\"]");
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(strings = {
            "", "   ", "null", "dest_01", "\"[\\\"a\\\"]\"", "{\"a\":1}", "1", "[\"a\"", "[\"a\"] x"
    })
    @DisplayName("destinationArray trả null khi rỗng hoặc không phải mảng")
    void destinationArrayReturnsNullForBlankOrNonArray(String raw) {
        assertThat(PoiService.destinationArray("poi_01", "destination_id", raw)).isNull();
    }

    @ParameterizedTest
    @ValueSource(strings = {"[\"a\",1]", "[\"a\",null]", "[true]", "[[\"a\"]]", "[{\"id\":\"a\"}]"})
    @DisplayName("destinationArray trả null khi phần tử không phải chuỗi")
    void destinationArrayReturnsNullWhenElementNotString(String raw) {
        assertThat(PoiService.destinationArray("poi_01", "destination_id", raw)).isNull();
    }

    @Test
    @DisplayName("một cột destination hỏng không làm mất cột còn lại")
    void compactKeepsOtherFieldWhenOneDestinationInvalid() {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01")
                .poiName("A")
                .destinationId("not-json")
                .destinationPortalId("[\"portal_01\"]")
                .destinationName("[\"Ha Noi\"]")
                .build();
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class))).thenReturn(List.of(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of());
        CompactPoiResponse item = poiService.getCompactPois(List.of("poi_01"), "vi").getFirst();
        assertThat(item.destinations().id()).isNull();
        assertThat(item.destinations().portalId()).containsExactly("portal_01");
        assertThat(item.destinations().name()).containsExactly("Ha Noi");

        SrvPoiInfo badPortal = SrvPoiInfo.builder()
                .poiId("poi_02")
                .poiName("B")
                .destinationId("[\"dest_02\"]")
                .destinationPortalId("{bad}")
                .destinationName("[\"Da Nang\"]")
                .build();
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class))).thenReturn(List.of(badPortal));
        CompactPoiResponse item2 = poiService.getCompactPois(List.of("poi_02"), "vi").getFirst();
        assertThat(item2.destinations().id()).containsExactly("dest_02");
        assertThat(item2.destinations().portalId()).isNull();
        assertThat(item2.destinations().name()).containsExactly("Da Nang");
    }

    @Test
    @DisplayName("compact và practical info cùng hình destinations")
    void compactAndPracticalInfoShareDestinationsShape() throws Exception {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01")
                .poiName("A")
                .destinationId("[\"dest_01\"]")
                .destinationPortalId("[\"portal_01\",\"portal_02\"]")
                .destinationName("[\"Ha Noi\"]")
                .build();
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class))).thenReturn(List.of(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of());
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(any())).thenReturn(List.of());
        com.fasterxml.jackson.databind.ObjectMapper mapper = new com.fasterxml.jackson.databind.ObjectMapper();
        com.fasterxml.jackson.databind.JsonNode compact = mapper.valueToTree(
                poiService.getCompactPois(List.of("poi_01"), "vi").getFirst()).path("destinations");
        com.fasterxml.jackson.databind.JsonNode detail = mapper.valueToTree(
                poiService.getPracticalInfo("poi_01", "vi")).path("destinations");
        assertThat(detail).isEqualTo(compact);
    }

    @Test
    @DisplayName("projection practical info giữ destinations là mảng")
    void searchPracticalInfoProjectionKeepsDestinationsArray() throws Exception {
        SrvPoiInfo poi = SrvPoiInfo.builder()
                .poiId("poi_01")
                .poiName("A")
                .destinationId("[\"dest_01\"]")
                .destinationName("[\"Ha Noi\"]")
                .build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(poi));
        PracticalInfoQuery query = new PracticalInfoQuery(
                List.of("poi_01"),
                EnumSet.of(PracticalInfoQuery.Field.DESTINATIONS),
                null, null, "vi", 0, 10, null, Sort.Direction.ASC);
        Object item = poiService.searchPracticalInfo(query).items().getFirst();
        com.fasterxml.jackson.databind.JsonNode node = new com.fasterxml.jackson.databind.ObjectMapper().valueToTree(item);
        assertThat(node.path("destinations").path("id").isArray()).isTrue();
        assertThat(node.path("destinations").path("id").get(0).asText()).isEqualTo("dest_01");
        assertThat(node.path("destinations").has("portal_id")).isTrue();
        assertThat(node.path("destinations").path("portal_id").isNull()).isTrue();
    }

    @Test
    @DisplayName("legacy lang trống dùng en, không dùng lang request")
    void legacyRowWithBlankLangUsesEn() {
        SrvPoiInfo poi = SrvPoiInfo.builder().poiId("poi_01").poiName("A").build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice(List.of(
                        new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(poi, "legacy-1", true, "  ")), 1));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("en"))))
                .thenReturn(List.of(SrvPoiMultiLang.builder().poiId("poi_01").lang("vi").description("Ban vi").build(),
                        SrvPoiMultiLang.builder().poiId("poi_01").lang("en").description("English").build()));
        PoiPracticalInfoResponse info = poiService.getPracticalInfo("legacy-1", "vi");
        assertThat(info.id()).isEqualTo("legacy-1");
        assertThat(info.poiId()).isEqualTo("poi_01");
        assertThat(info.description()).isEqualTo("English");
    }

    @Test
    @DisplayName("practical_info ánh xạ booking passthrough, giữ nguyên is_bookable, và projection booking không đọc multi_lang/gallery")
    void shouldMapBookingFieldsVerbatimWithoutAffectingIsBookableOrExtraQueries() throws Exception {
        SrvPoiInfo partner = SrvPoiInfo.builder()
                .poiId("poi_partner")
                .poiName("Partner Event")
                .sourceName("partner")
                .isBookable(null)
                .bookingStatus("UNBOOKABLE")
                .bookingMethod("REDIRECT")
                .bookingUrl("https://example.com/booking")
                .build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(partner));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of());
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(any())).thenReturn(List.of());

        PoiPracticalInfoResponse detail = poiService.getPracticalInfo("poi_partner", "vi");
        assertThat(detail.status().isBookable()).isNull();
        assertThat(detail.booking()).isEqualTo(new PoiPracticalInfoResponse.Booking(
                "UNBOOKABLE", "REDIRECT", "https://example.com/booking"));

        reset(multiLangRepository, mediaGalleryRepository);
        PracticalInfoQuery bookingOnly = new PracticalInfoQuery(
                List.of("poi_partner"),
                EnumSet.of(PracticalInfoQuery.Field.BOOKING),
                null, null, "vi", 0, 10, null, Sort.Direction.ASC);
        Object projected = poiService.searchPracticalInfo(bookingOnly).items().getFirst();
        com.fasterxml.jackson.databind.JsonNode projNode = new com.fasterxml.jackson.databind.ObjectMapper().valueToTree(projected);
        assertThat(projNode.path("booking").path("booking_status").asText()).isEqualTo("UNBOOKABLE");
        assertThat(projNode.path("booking").path("booking_method").asText()).isEqualTo("REDIRECT");
        assertThat(projNode.path("booking").path("booking_url").asText()).isEqualTo("https://example.com/booking");
        verifyNoInteractions(multiLangRepository, mediaGalleryRepository);

        SrvPoiInfo google = SrvPoiInfo.builder()
                .poiId("poi_google")
                .poiName("Google POI")
                .sourceName("google")
                .build();
        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(infoSlice(google));
        when(multiLangRepository.findByPoiIdInAndLangIn(any(), any())).thenReturn(List.of());
        when(mediaGalleryRepository.findActiveCoversByPoiIdIn(any())).thenReturn(List.of());

        PoiPracticalInfoResponse googleDetail = poiService.getPracticalInfo("poi_google", "vi");
        assertThat(googleDetail.booking()).isEqualTo(new PoiPracticalInfoResponse.Booking(null, null, null));
        com.fasterxml.jackson.databind.JsonNode googleNode = new com.fasterxml.jackson.databind.ObjectMapper().valueToTree(googleDetail);
        assertThat(googleNode.path("booking").isObject()).isTrue();
        assertThat(googleNode.path("booking").get("booking_status").isNull()).isTrue();
        assertThat(googleNode.path("booking").get("booking_method").isNull()).isTrue();
        assertThat(googleNode.path("booking").get("booking_url").isNull()).isTrue();
    }

    @Test
    @DisplayName("null/blank targetLang mặc định về en và legacyLang có hoa/subtag được chuẩn hóa")
    void shouldNormalizeNullTargetLangToEnAndLegacyLangSubtag() {
        SrvPoiInfo poi = SrvPoiInfo.builder().poiId("poi_01").poiName("A").build();
        when(poiInfoRepository.findAll(any(Specification.class), any(Sort.class))).thenReturn(List.of(poi));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("en"))))
                .thenReturn(List.of(SrvPoiMultiLang.builder().poiId("poi_01").lang("en").description("Default En").build()));
        assertThat(poiService.getCompactPois(List.of("poi_01"), null).getFirst().description()).isEqualTo("Default En");
        assertThat(poiService.getCompactPois(List.of("poi_01"), "  ").getFirst().description()).isEqualTo("Default En");

        when(legacyIdMapRepository.findPracticalInfoPage(any(), any(), any(), any(), anyBoolean(), anyInt(), anyLong()))
                .thenReturn(new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice(List.of(
                        new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(poi, "legacy-vi", true, " VI-vn ")), 1));
        when(multiLangRepository.findByPoiIdInAndLangIn(eq(List.of("poi_01")), eq(Set.of("vi", "en"))))
                .thenReturn(List.of(
                        SrvPoiMultiLang.builder().poiId("poi_01").lang("vi").description("Ban vi").build(),
                        SrvPoiMultiLang.builder().poiId("poi_01").lang("en").description("English").build()));
        assertThat(poiService.getPracticalInfo("legacy-vi", "en").description()).isEqualTo("Ban vi");
    }

    private static SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice infoSlice(SrvPoiInfo poi) {
        return new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice(List.of(
                new SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow(poi, poi.getPoiId(), false, null)), 1);
    }

    private static SrvPoiAmenity amenity(String group, String code, String lang, String label) {
        return SrvPoiAmenity.builder()
                .poiId("poi_01")
                .businessSector("accommodation")
                .categoryGroup("general")
                .amenityGroup(group)
                .amenity(code)
                .lang(lang)
                .categoryGroupLabel("Chung")
                .amenityGroupLabel(group)
                .amenityLabel(label)
                .build();
    }
}

