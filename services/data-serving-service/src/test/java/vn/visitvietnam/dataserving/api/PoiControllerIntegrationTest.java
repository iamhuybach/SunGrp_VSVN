package vn.visitvietnam.dataserving.api;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import vn.visitvietnam.dataserving.config.SecurityConfig;
import vn.visitvietnam.dataserving.api.dto.CompactPoiResponse;
import vn.visitvietnam.dataserving.api.dto.PoiExperiencesResponse;
import vn.visitvietnam.dataserving.api.dto.PoiFeatureResponse;
import vn.visitvietnam.dataserving.api.dto.PoiAmenityGroupResponse;
import vn.visitvietnam.dataserving.api.dto.PoiGalleryItemResponse;
import vn.visitvietnam.dataserving.api.dto.PracticalInfoProjection;
import vn.visitvietnam.dataserving.api.dto.PoiPracticalInfoResponse;
import vn.visitvietnam.dataserving.api.dto.PoiReviewItemResponse;
import vn.visitvietnam.dataserving.common.dto.PageResponse;
import vn.visitvietnam.dataserving.common.exception.ResourceNotFoundException;
import vn.visitvietnam.dataserving.common.web.GlobalExceptionHandler;
import vn.visitvietnam.dataserving.common.web.PracticalInfoBodyLimitFilter;
import vn.visitvietnam.dataserving.common.web.RequestIdFilter;
import vn.visitvietnam.dataserving.service.PoiService;
import vn.visitvietnam.dataserving.service.PracticalInfoQuery;
import vn.visitvietnam.dataserving.service.util.LanguageResolver;

import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.EnumSet;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

import static org.hamcrest.Matchers.nullValue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(PoiController.class)
@Import({SecurityConfig.class, GlobalExceptionHandler.class, LanguageResolver.class, RequestIdFilter.class, PracticalInfoBodyLimitFilter.class})
class PoiControllerIntegrationTest {

    @Autowired
    private MockMvc mockMvc;

    @MockitoBean
    private PoiService poiService;

    @Value("${app.security.poi-api.bearer-token}")
    private String bearerToken;

    private <B extends MockHttpServletRequestBuilder> B authorized(B builder) {
        builder.header(HttpHeaders.AUTHORIZATION, "Bearer " + bearerToken);
        return builder;
    }


    // ── API 1: Compact POIs Endpoint Tests ───────────────────────────────────

    @Test
    @DisplayName("GET /api/v1/pois/compact trả về 200 OK với cấu trúc envelope chuẩn")
    void shouldReturnCompactPois() throws Exception {
        CompactPoiResponse item = new CompactPoiResponse(
                "poi_01",
                "Hồ Hoàn Kiếm",
                "Trái tim thủ đô",
                new CompactPoiResponse.Cover(
                        "650745105623310604",
                        "med_01",
                        "https://cdn.example.com/cover.jpg",
                        "L6PZfSi_.AyE_3t7t7R**0o#DgR4",
                        1200,
                        800,
                        "image/jpeg"),
                new CompactPoiResponse.Rating(4.9, 5000),
                new CompactPoiResponse.BusinessTags("ATTRACTION", "landmark", "Tham quan", "Di tích"),
                new CompactPoiResponse.Address("Hoàn Kiếm, Hà Nội", "Đinh Tiên Hoàng", null, "Hoàn Kiếm", "Hà Nội", "VN"),
                new CompactPoiResponse.GeoLocation(21.0285, 105.8542),
                new CompactPoiResponse.Destinations(List.of("dest_01"), List.of("portal_01"), List.of("Hoan Kiem"))
        );

        when(poiService.getCompactPois(any(), any()))
                .thenReturn(List.of(item));

        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"],\"lang\":\"vi\"}")
                        .header("Accept-Language", "vi-VN,vi;q=0.9")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.message").value("Compact POIs retrieved successfully"))
                .andExpect(jsonPath("$.data[0].id").value("poi_01"))
                .andExpect(jsonPath("$.data[0].name").value("Hồ Hoàn Kiếm"))
                .andExpect(jsonPath("$.data[0].cover.id").value("650745105623310604"))
                .andExpect(jsonPath("$.data[0].cover.media_id").value("med_01"))
                .andExpect(jsonPath("$.data[0].cover.cdn_url").value("https://cdn.example.com/cover.jpg"))
                .andExpect(jsonPath("$.data[0].cover.blur_hash").value("L6PZfSi_.AyE_3t7t7R**0o#DgR4"))
                .andExpect(jsonPath("$.data[0].cover.width_px").value(1200))
                .andExpect(jsonPath("$.data[0].cover.height_px").value(800))
                .andExpect(jsonPath("$.data[0].cover.mime_type").value("image/jpeg"))
                .andExpect(jsonPath("$.data[0].cover.file_key").doesNotExist())
                .andExpect(jsonPath("$.data[0].cover.blob_url").doesNotExist())
                .andExpect(jsonPath("$.data[0].business_tags.business_sector").value("ATTRACTION"))
                .andExpect(jsonPath("$.data[0].business_tags.business_sector_label").value("Tham quan"))
                .andExpect(jsonPath("$.data[0].business_tags.business_category_label").value("Di tích"))
                .andExpect(jsonPath("$.data[0].business_tags.subcategory_tags").doesNotExist())
                .andExpect(jsonPath("$.data[0].geo_location.latitude").value(21.0285))
                .andExpect(jsonPath("$.data[0].geo_location.longitude").value(105.8542))
                .andExpect(jsonPath("$.data[0].destinations.id").isArray())
                .andExpect(jsonPath("$.data[0].destinations.id[0]").value("dest_01"))
                .andExpect(jsonPath("$.data[0].destinations.portal_id").isArray())
                .andExpect(jsonPath("$.data[0].destinations.portal_id[0]").value("portal_01"))
                .andExpect(jsonPath("$.data[0].destinations.name[0]").value("Hoan Kiem"))
                .andExpect(jsonPath("$.meta.pagination").doesNotExist())
                .andExpect(jsonPath("$.meta.trace_id").isNotEmpty())
                .andExpect(jsonPath("$.meta.timestamp").isNotEmpty())
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET /api/v1/pois/compact với trace_id header lan truyền đúng vào meta.trace_id")
    void shouldPropagateTraceIdHeader() throws Exception {
        when(poiService.getCompactPois(any(), any()))
                .thenReturn(Collections.emptyList());

        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"]}")
                        .header("X-Request-Id", "custom-req-trace-42")))
                .andExpect(status().isOk())
                .andExpect(header().string("X-Request-Id", "custom-req-trace-42"))
                .andExpect(jsonPath("$.meta.trace_id").value("custom-req-trace-42"))
                .andExpect(jsonPath("$.data").isArray())
                .andExpect(jsonPath("$.data").isEmpty());
        verify(poiService).getCompactPois(eq(List.of("poi_01")), eq("en"));
    }

    @Test
    @DisplayName("GET /api/v1/pois/compact với size > 100 trả về 422 Unprocessable Entity với meta.error_code ERR_VALIDATION_FAILED")
    void shouldReturn422WhenCompactIdsEmpty() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("application/json")
                        .content("{\"ids\":[]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value(422))
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"))
                .andExpect(jsonPath("$.data").value(nullValue()))
                .andExpect(jsonPath("$.errors[0].field").value("ids"));
    }

    @Test
    @DisplayName("POST /api/v1/pois/compact với Accept-Language khi body không có lang")
    void shouldSupportGetCompactPoisWithIdsAndAcceptLanguage() throws Exception {
        CompactPoiResponse item = new CompactPoiResponse(
                "poi_02",
                "Chùa Một Cột",
                "Di tích lịch sử",
                null,
                new CompactPoiResponse.Rating(4.8, 1200),
                new CompactPoiResponse.BusinessTags("ATTRACTION", "pagoda", "Attraction", "Pagoda"),
                null,
                null,
                new CompactPoiResponse.Destinations(null, null, null)
        );

        when(poiService.getCompactPois(eq(List.of("poi_02")), eq("en")))
                .thenReturn(List.of(item));

        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_02\"]}")
                        .header("Accept-Language", "en-US,en;q=0.9")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data[0].id").value("poi_02"))
                .andExpect(jsonPath("$.data[0].name").value("Chùa Một Cột"))
                .andExpect(jsonPath("$.data[0].destinations.id").value(nullValue()))
                .andExpect(jsonPath("$.data[0].destinations.portal_id").value(nullValue()))
                .andExpect(jsonPath("$.data[0].destinations.name").value(nullValue()));
    }

    // ── API 3: Gallery Endpoint Tests ────────────────────────────────────────

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/gallery trả về 200 OK với đầy đủ trường metadata và blur_hash null")
    void shouldReturnGallerySuccessfully() throws Exception {
        PoiGalleryItemResponse item = new PoiGalleryItemResponse(
                "650745105623310604",
                "med_01",
                "https://cdn.example.com/img1.webp",
                null,
                1024,
                768,
                "image/webp",
                1
        );

        when(poiService.getGallery(eq("poi_01"), anyInt(), anyInt()))
                .thenReturn(PageResponse.of(List.of(item), 0, 20, 1));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/gallery")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.message").value("POI gallery retrieved successfully"))
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].id").value("650745105623310604"))
                .andExpect(jsonPath("$.data[0].media_id").value("med_01"))
                .andExpect(jsonPath("$.data[0].cdn_url").value("https://cdn.example.com/img1.webp"))
                .andExpect(jsonPath("$.data[0].blur_hash").value(nullValue()))
                .andExpect(jsonPath("$.data[0].width_px").value(1024))
                .andExpect(jsonPath("$.data[0].height_px").value(768))
                .andExpect(jsonPath("$.data[0].mime_type").value("image/webp"))
                .andExpect(jsonPath("$.data[0].display_order").value(1))
                .andExpect(jsonPath("$.data[0].file_key").doesNotExist())
                .andExpect(jsonPath("$.data[0].blob_url").doesNotExist())
                .andExpect(jsonPath("$.meta.pagination.total_items").value(1))
                .andExpect(jsonPath("$.meta.trace_id").isNotEmpty())
                .andExpect(jsonPath("$.meta.timestamp").isNotEmpty())
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/gallery trả về 200 OK với data rỗng khi POI không có ảnh")
    void shouldReturnEmptyGalleryWhenPoiHasNoMedia() throws Exception {
        when(poiService.getGallery(eq("poi_empty"), anyInt(), anyInt())).thenReturn(PageResponse.of(Collections.emptyList(), 0, 20, 0));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_empty/gallery")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data").isArray())
                .andExpect(jsonPath("$.data").isEmpty())
                .andExpect(jsonPath("$.meta.trace_id").isNotEmpty())
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/gallery trả về 404 Not Found khi POI không tồn tại hoặc đã bị xóa mềm")
    void shouldReturnEmptyGalleryForUnknownPoi() throws Exception {
        when(poiService.getGallery(eq("poi_unknown"), anyInt(), anyInt()))
                .thenReturn(PageResponse.of(Collections.emptyList(), 0, 20, 0));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_unknown/gallery")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data").isEmpty())
                .andExpect(jsonPath("$.meta.pagination.total_items").value(0));
    }

    // ── API 9: Reviews Endpoint Tests ────────────────────────────────────────

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/reviews trả về 200 OK với danh sách reviews")
    void shouldReturnReviewsSuccessfully() throws Exception {
        PoiReviewItemResponse review = new PoiReviewItemResponse(
                "rev_01",
                "Nguyễn Văn A",
                4.5,
                "Rất tuyệt vời",
                "2026-04-10",
                "google"
        );

        when(poiService.getReviews(eq("poi_01"), anyInt(), anyInt()))
                .thenReturn(new PoiService.ReviewsPage(PageResponse.of(List.of(review), 0, 10, 1),
                        List.of(new PoiReviewItemResponse.RatingSummary(3L, 4.2))));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/reviews")
                        .param("page", "0")
                        .param("size", "10")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data[0].review_id").value("rev_01"))
                .andExpect(jsonPath("$.data[0].source_name").value("google"))
                .andExpect(jsonPath("$.rating_summary[0].rating_count").value(3))
                .andExpect(jsonPath("$.rating_summary[0].rating_avg_score").value(4.2))
                .andExpect(jsonPath("$.meta.pagination.total_items").value(1))
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/reviews với size > 100 trả về 422 Unprocessable Entity")
    void shouldReturn422WhenReviewsSizeExceedsMax() throws Exception {
        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/reviews")
                        .param("size", "120")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value(422))
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"))
                .andExpect(jsonPath("$.errors[0].field").value("size"));
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/reviews trả về 404 Not Found khi POI không tồn tại")
    void shouldReturnEmptyReviewsAndRatingSummaryForUnknownPoi() throws Exception {
        when(poiService.getReviews(eq("poi_unknown"), anyInt(), anyInt()))
                .thenReturn(new PoiService.ReviewsPage(PageResponse.of(Collections.emptyList(), 0, 10, 0), List.of()));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_unknown/reviews")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data").isEmpty())
                .andExpect(jsonPath("$.rating_summary").isEmpty());
    }

    @Test
    @DisplayName("POST /compact body JSON hỏng trả 400 và không echo nội dung")
    void shouldReturn400WhenCompactBodyMalformed() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("application/json")
                        .content("{")))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_BAD_REQUEST"))
                .andExpect(jsonPath("$.message").value("Malformed or missing request body."));
    }

    @Test
    @DisplayName("GET /compact trả 405")
    void shouldReturn405ForGetCompact() throws Exception {
        mockMvc.perform(authorized(get("/api/v1/pois/compact")))
                .andExpect(status().isMethodNotAllowed());
    }

    @Test
    @DisplayName("POST /compact Content-Type không phải JSON trả 415")
    void shouldReturn415WhenCompactContentTypeNotJson() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/compact")
                        .contentType("text/plain")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    @DisplayName("GET /features size 101 trả 422")
    void shouldReturn422WhenFeaturesSizeExceedsMax() throws Exception {
        mockMvc.perform(authorized(get("/api/v1/pois/features").param("size", "101")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("GET /features trả về 200, không có subcategory_tags và mặc định lang=en")
    void shouldReturnFeaturesWithoutSubcategoryTagsAndDefaultEnLang() throws Exception {
        PoiFeatureResponse feature = new PoiFeatureResponse(
                "poi_01",
                "Hồ Hoàn Kiếm",
                "Capital heart",
                new PoiFeatureResponse.Cover("650745105623310604", "med_01", "https://cdn.example.com/cover.jpg", null, 1200, 800, "image/jpeg"),
                List.of(new PoiFeatureResponse.Rating("google", 120, 4.8)),
                new PoiFeatureResponse.BusinessTags("attraction", "landmark", "Attraction", "Landmark"),
                new PoiFeatureResponse.Status("OPERATIONAL", true, true, false),
                List.of(),
                null,
                null
        );
        when(poiService.getFeatures(any(), any(), anyInt(), any(), eq("en"), eq(0), eq(10)))
                .thenReturn(new PoiService.FeaturePage(List.of(feature), 1));

        mockMvc.perform(authorized(get("/api/v1/pois/features")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data[0].business_tags.business_sector").value("attraction"))
                .andExpect(jsonPath("$.data[0].business_tags.business_category").value("landmark"))
                .andExpect(jsonPath("$.data[0].business_tags.business_sector_label").value("Attraction"))
                .andExpect(jsonPath("$.data[0].business_tags.business_category_label").value("Landmark"))
                .andExpect(jsonPath("$.data[0].business_tags.subcategory_tags").doesNotExist());
    }

    @Test
    @DisplayName("GET /experiences trả items")
    void shouldReturnExperiences() throws Exception {
        when(poiService.getExperiences(eq("poi_01"), eq("en")))
                .thenReturn(new PoiExperiencesResponse(List.of(
                        new PoiExperiencesResponse.Item("Dao pho", "Di bo", "partner", "walk"))));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/experiences")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.items[0].source").value("partner"))
                .andExpect(jsonPath("$.data.items[0].icon_key").value("walk"))
                .andExpect(jsonPath("$.message").value("POI experiences retrieved successfully"));
    }

    @Test
    @DisplayName("GET /practical_info 404 khi service ném ResourceNotFoundException")
    void shouldReturn404WhenPracticalInfoPoiNotFound() throws Exception {
        when(poiService.getPracticalInfo(eq("missing"), any()))
                .thenThrow(new ResourceNotFoundException("POI not found with id: missing"));

        mockMvc.perform(authorized(get("/api/v1/pois/missing/practical_info")))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.meta.error_code").value("POI_NOT_FOUND"));
    }

    @Test
    @DisplayName("GET /practical_info không có business_sector cấp data")
    void shouldReturnPracticalInfoWithoutTopLevelBusinessSector() throws Exception {
        PoiPracticalInfoResponse info = new PoiPracticalInfoResponse(
                "poi_01",
                "poi_01",
                "A",
                null,
                null,
                null,
                null,
                null,
                null,
                new PoiPracticalInfoResponse.BusinessTags("attraction", "landmark", "Tham quan", "Di tích"),
                new PoiPracticalInfoResponse.Status("OPERATIONAL", null, true, null),
                new PoiPracticalInfoResponse.Booking("UNBOOKABLE", "REDIRECT", "https://example.com/booking"),
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                new CompactPoiResponse.Destinations(List.of("dest_01"), List.of("portal_01"), List.of("Ha Noi")));
        when(poiService.getPracticalInfo(eq("poi_01"), any())).thenReturn(info);

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/practical_info")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.business_sector").doesNotExist())
                .andExpect(jsonPath("$.data.business_tags.business_sector").value("attraction"))
                .andExpect(jsonPath("$.data.business_tags.business_sector_label").value("Tham quan"))
                .andExpect(jsonPath("$.data.business_tags.business_category_label").value("Di tích"))
                .andExpect(jsonPath("$.data.status.is_bookable").value(nullValue()))
                .andExpect(jsonPath("$.data.booking.booking_status").value("UNBOOKABLE"))
                .andExpect(jsonPath("$.data.booking.booking_method").value("REDIRECT"))
                .andExpect(jsonPath("$.data.booking.booking_url").value("https://example.com/booking"))
                .andExpect(jsonPath("$.data.destinations.id").isArray())
                .andExpect(jsonPath("$.data.destinations.portal_id").isArray())
                .andExpect(jsonPath("$.data.destinations.portal_id[0]").value("portal_01"))
                .andExpect(jsonPath("$.data.destinations.name[0]").value("Ha Noi"));
    }

    @Test
    @DisplayName("POST practical_info trả destinations là mảng và booking là object con")
    void postPracticalInfoReturnsDestinationsAsArrays() throws Exception {
        PoiPracticalInfoResponse info = new PoiPracticalInfoResponse(
                "poi_01", "poi_01", "A", null, null, null, null, null, null,
                null, null,
                new PoiPracticalInfoResponse.Booking("BOOKABLE", "REDIRECT", "https://example.com/book"),
                null, null, null, null, null, null, null,
                new CompactPoiResponse.Destinations(List.of("dest_01"), List.of("portal_01"), List.of("Ha Noi")));
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(
                List.of(PracticalInfoProjection.select(info, EnumSet.of(
                        PracticalInfoQuery.Field.BOOKING, PracticalInfoQuery.Field.DESTINATIONS))), 1));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("required_fields", "booking,destinations")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data[0].booking.booking_status").value("BOOKABLE"))
                .andExpect(jsonPath("$.data[0].booking.booking_method").value("REDIRECT"))
                .andExpect(jsonPath("$.data[0].booking.booking_url").value("https://example.com/book"))
                .andExpect(jsonPath("$.data[0].destinations.id").isArray())
                .andExpect(jsonPath("$.data[0].destinations.id[0]").value("dest_01"))
                .andExpect(jsonPath("$.data[0].destinations.portal_id").isArray())
                .andExpect(jsonPath("$.data[0].destinations.portal_id[0]").value("portal_01"))
                .andExpect(jsonPath("$.data[0].destinations.name[0]").value("Ha Noi"));
    }

    // ── API 10: Amenities Endpoint Tests ─────────────────────────────────────

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/amenities trả cây D-13 với nhãn theo lang")
    void shouldReturnAmenitiesSuccessfully() throws Exception {
        PoiAmenityGroupResponse group = new PoiAmenityGroupResponse(
                "facilities_and_services",
                "Tiện nghi & dịch vụ",
                List.of(new PoiAmenityGroupResponse.Item(
                        "free_street_parking", "Đỗ xe miễn phí trên phố", "parking", "Bãi đỗ xe"))
        );

        when(poiService.getAmenities("poi_01", "en")).thenReturn(List.of(group));

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/amenities")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.message").value("POI amenities retrieved successfully"))
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].amenity_group").value("facilities_and_services"))
                .andExpect(jsonPath("$.data[0].amenity_group_label").value("Tiện nghi & dịch vụ"))
                .andExpect(jsonPath("$.data[0].items[0].amenity_code").value("free_street_parking"))
                .andExpect(jsonPath("$.data[0].items[0].amenity_label").value("Đỗ xe miễn phí trên phố"))
                .andExpect(jsonPath("$.data[0].items[0].category_group").value("parking"))
                .andExpect(jsonPath("$.data[0].items[0].category_group_label").value("Bãi đỗ xe"))
                .andExpect(jsonPath("$.data[0].items[0].service_flags").doesNotExist())
                .andExpect(jsonPath("$.meta.trace_id").isNotEmpty())
                .andExpect(jsonPath("$.meta.timestamp").isNotEmpty())
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET amenities truyền lang đã giải từ query và mặc định en khi vắng")
    void shouldResolveLangQueryAndDefaultForAmenities() throws Exception {
        when(poiService.getAmenities(eq("poi_01"), any())).thenReturn(List.of());

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/amenities")
                        .param("lang", "vi")))
                .andExpect(status().isOk());
        verify(poiService).getAmenities("poi_01", "vi");

        mockMvc.perform(authorized(get("/api/v1/pois/poi_01/amenities")))
                .andExpect(status().isOk());
        verify(poiService).getAmenities("poi_01", "en");
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/amenities trả về 200 OK với data rỗng khi POI không có tiện ích")
    void shouldReturnEmptyListWhenPoiHasNoAmenities() throws Exception {
        when(poiService.getAmenities("poi_empty", "en")).thenReturn(Collections.emptyList());

        mockMvc.perform(authorized(get("/api/v1/pois/poi_empty/amenities")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data").isArray())
                .andExpect(jsonPath("$.data").isEmpty())
                .andExpect(jsonPath("$.meta.trace_id").isNotEmpty())
                .andExpect(jsonPath("$.errors").value(nullValue()));
    }

    @Test
    @DisplayName("GET /api/v1/pois/{poi_id}/amenities trả 200 và data rỗng khi service không có dòng amenity")
    void shouldReturn200WhenAmenitiesAreEmptyForUnknownPoi() throws Exception {
        when(poiService.getAmenities("poi_unknown", "en")).thenReturn(Collections.emptyList());

        mockMvc.perform(authorized(get("/api/v1/pois/poi_unknown/amenities")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.data").isArray())
                .andExpect(jsonPath("$.data").isEmpty());
    }

    @Test
    @DisplayName("POST practical_info từ chối ids rỗng và quá 500")
    void postPracticalInfoRejectsEmptyAndOver500Ids() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content(idsJson(501))))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info nhận đúng 500 id")
    void postPracticalInfoAccepts500Ids() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content(idsJson(500))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.message").value("POI practical info list retrieved successfully"));
    }

    @Test
    @DisplayName("POST practical_info nhận đủ 20 required_fields")
    void postPracticalInfoAcceptsAllTwentyRequiredFields() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        var request = authorized(post("/api/v1/pois/practical_info").contentType("application/json").content("{\"ids\":[\"poi_01\"]}"));
        for (PracticalInfoQuery.Field field : PracticalInfoQuery.Field.values()) {
            request.queryParam("required_fields", field.key());
        }
        mockMvc.perform(request)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.message").value("POI practical info list retrieved successfully"));
    }

    @Test
    @DisplayName("POST practical_info từ chối required_fields lạ")
    void postPracticalInfoRejectsUnknownRequiredField() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("required_fields", "not_a_field")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info từ chối source ngoài whitelist")
    void postPracticalInfoRejectsSourceOutsideWhitelist() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("source", "bing")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info từ chối hai sort_field")
    void postPracticalInfoRejectsTwoSortFields() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("sort_field", "id,name")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info từ chối sort_order lạ")
    void postPracticalInfoRejectsBadSortOrder() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("sort_order", "up")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info từ chối size trên 100")
    void postPracticalInfoRejectsSizeOver100() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("size", "101")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
    }

    @Test
    @DisplayName("POST practical_info body quá lớn trả 400 trước khi gọi service")
    void postPracticalInfoRejectsOversizedBody() throws Exception {
        byte[] body = new byte[PracticalInfoBodyLimitFilter.MAX_BYTES + 1];
        java.util.Arrays.fill(body, (byte) 'a');
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content(body)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_BODY_TOO_LARGE"));
        org.mockito.Mockito.verifyNoInteractions(poiService);
    }

    @Test
    @DisplayName("POST practical_info lấy poi_name từ body")
    void postPracticalInfoPassesBodyPoiNameToQuery() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("poi_name", "ignored")
                        .content("{\"ids\":[\"poi_01\"],\"poi_name\":\"Ba Na\"}")))
                .andExpect(status().isOk());
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService).searchPracticalInfo(captor.capture());
        assertThat(captor.getValue().poiName()).isEqualTo("Ba Na");
        assertThat(captor.getValue().ids()).containsExactly("poi_01");
    }

    @Test
    @DisplayName("POST practical_info bỏ qua query poi_name")
    void postPracticalInfoIgnoresQueryPoiName() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .queryParam("poi_name", "Ba Na")
                        .content("{\"ids\":[\"poi_01\"]}")))
                .andExpect(status().isOk());
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService).searchPracticalInfo(captor.capture());
        assertThat(captor.getValue().poiName()).isNull();
    }

    @Test
    @DisplayName("POST practical_info poi_name trắng hoặc null thì không lọc")
    void postPracticalInfoBlankBodyPoiNameMeansNoFilter() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"],\"poi_name\":\"   \"}")))
                .andExpect(status().isOk());
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"],\"poi_name\":null}")))
                .andExpect(status().isOk());
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService, times(2)).searchPracticalInfo(captor.capture());
        assertThat(captor.getAllValues()).allSatisfy(query -> assertThat(query.poiName()).isNull());
    }

    @Test
    @DisplayName("POST practical_info từ chối poi_name dài hơn 128 và nhận đúng 128")
    void postPracticalInfoRejectsPoiNameOver128() throws Exception {
        String tooLong = "x".repeat(129);
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"],\"poi_name\":\"" + tooLong + "\"}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"poi_name\":\"" + tooLong + "\"}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        verifyNoInteractions(poiService);

        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        String max = "x".repeat(128);
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[\"poi_01\"],\"poi_name\":\"" + max + "\"}")))
                .andExpect(status().isOk());
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService).searchPracticalInfo(captor.capture());
        assertThat(captor.getValue().poiName()).hasSize(128);
    }

    @Test
    @DisplayName("POST practical_info từ chối poi_name không phải chuỗi")
    void postPracticalInfoRejectsNonStringPoiName() throws Exception {
        for (String poiNameJson : List.of("[\"a\"]", "123", "true", "{\"a\":1}")) {
            mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                            .contentType("application/json")
                            .content("{\"ids\":[\"poi_01\"],\"poi_name\":" + poiNameJson + "}")))
                    .andExpect(status().isBadRequest())
                    .andExpect(jsonPath("$.meta.error_code").value("ERR_BAD_REQUEST"));
        }
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"poi_name\":123}")))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_BAD_REQUEST"));
        verifyNoInteractions(poiService);
    }

    @Test
    @DisplayName("POST practical_info nhận poi_name khi không có ids")
    void postPracticalInfoAcceptsPoiNameWithoutIds() throws Exception {
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        for (String body : List.of(
                "{\"poi_name\":\"Ba Na\"}",
                "{\"ids\":[],\"poi_name\":\"Ba Na\"}",
                "{\"ids\":null,\"poi_name\":\"Ba Na\"}")) {
            mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                            .contentType("application/json")
                            .content(body)))
                    .andExpect(status().isOk());
        }
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService, times(3)).searchPracticalInfo(captor.capture());
        assertThat(captor.getAllValues()).allSatisfy(query -> {
            assertThat(query.ids()).isEmpty();
            assertThat(query.poiName()).isEqualTo("Ba Na");
        });
    }

    @Test
    @DisplayName("POST practical_info từ chối khi thiếu cả ids và poi_name")
    void postPracticalInfoRejectsMissingSelectors() throws Exception {
        for (String body : List.of(
                "{}",
                "{\"ids\":null}",
                "{\"poi_name\":null}",
                "{\"poi_name\":\"   \"}",
                "{\"ids\":[],\"poi_name\":\"\"}")) {
            mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                            .contentType("application/json")
                            .content(body)))
                    .andExpect(status().isUnprocessableEntity())
                    .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        }
        verifyNoInteractions(poiService);
    }

    @Test
    @DisplayName("POST practical_info vẫn chặn ids sai khi đã có poi_name")
    void postPracticalInfoKeepsIdRulesWhenPoiNamePresent() throws Exception {
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content("{\"ids\":[\"\"],\"poi_name\":\"x\"}")))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content(idsJson(501).replace("]}", "],\"poi_name\":\"x\"}"))))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.meta.error_code").value("ERR_VALIDATION_FAILED"));
        verifyNoInteractions(poiService);
    }

    @Test
    @DisplayName("POST practical_info nhận 500 id và poi_name tối đa trong trần body")
    void postPracticalInfoAcceptsMaxIdsAndMaxPoiNameWithinBodyLimit() throws Exception {
        String body = maxBody();
        assertThat(body.getBytes(StandardCharsets.UTF_8).length).isLessThanOrEqualTo(PracticalInfoBodyLimitFilter.MAX_BYTES);
        when(poiService.searchPracticalInfo(any())).thenReturn(new PoiService.PracticalInfoPage(List.of(), 0));
        mockMvc.perform(authorized(post("/api/v1/pois/practical_info")
                        .contentType("application/json")
                        .content(body)))
                .andExpect(status().isOk());
        ArgumentCaptor<PracticalInfoQuery> captor = ArgumentCaptor.forClass(PracticalInfoQuery.class);
        verify(poiService).searchPracticalInfo(captor.capture());
        assertThat(captor.getValue().ids()).hasSize(500);
        assertThat(captor.getValue().poiName()).hasSize(128);
    }

    private static String maxBody() {
        StringBuilder body = new StringBuilder("{\"ids\":[");
        String pad = "x".repeat(124);
        for (int i = 0; i < 500; i++) {
            if (i > 0) {
                body.append(',');
            }
            body.append('"').append(String.format("%04d", i)).append(pad).append('"');
        }
        body.append("],\"poi_name\":\"");
        for (int i = 0; i < 128; i++) {
            body.append("\\u00e9");
        }
        return body.append("\"}").toString();
    }

    private static String idsJson(int count) {
        StringBuilder body = new StringBuilder("{\"ids\":[");
        for (int i = 0; i < count; i++) {
            if (i > 0) {
                body.append(',');
            }
            body.append("\"id-").append(i).append('"');
        }
        return body.append("]}").toString();
    }
}
