package vn.visitvietnam.dataserving.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.transaction.annotation.Transactional;
import vn.visitvietnam.dataserving.TestcontainersConfiguration;
import vn.visitvietnam.dataserving.domain.entity.SrvPoiInfo;
import vn.visitvietnam.dataserving.domain.repository.SrvPoiInfoRepository;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Import(TestcontainersConfiguration.class)
@SpringBootTest(properties = "spring.jpa.properties.hibernate.session_factory.statement_inspector=vn.visitvietnam.dataserving.service.CountingStatementInspector")
@AutoConfigureMockMvc
@Transactional
class LegacyAndPracticalInfoIntegrationTest {

    private static final String NEW_ID = "new-poi-1";
    private static final String OLD_ID = "legacy-poi-1";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private SrvPoiInfoRepository srvPoiInfoRepository;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Value("${app.security.poi-api.bearer-token}")
    private String token;

    @BeforeEach
    void seed() {
        jdbc.update("DELETE FROM apps.srv_poi_legacy_id_map");
        jdbc.update("DELETE FROM apps.srv_poi_review");
        jdbc.update("DELETE FROM apps.srv_poi_media_gallery");
        jdbc.update("DELETE FROM apps.srv_poi_amenity");
        jdbc.update("DELETE FROM apps.srv_poi_multi_lang");
        jdbc.update("DELETE FROM apps.srv_poi_info");
        insertInfo(NEW_ID, "Sample Cafe", "partner", "[{\"a\":1}]");
        insertMap(OLD_ID, NEW_ID, "OK");
        jdbc.update(
                "INSERT INTO apps.srv_poi_multi_lang (poi_id, lang, description, experience) VALUES (?,?,?,?)",
                NEW_ID, "vi", "Mo ta", "[{\"title\":\"Walk\",\"description\":\"Path\",\"keyword\":\"walk\"}]");
        jdbc.update(
                "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, is_cover, is_active, blob_url, cdn_url, file_id) VALUES (?,?,?,?,?,?,?)",
                "media-1", NEW_ID, true, true, "pois/media-1.jpg", "https://cdn.example.com/media-1.jpg", "646979679038773133");
        jdbc.update(
                "INSERT INTO apps.srv_poi_review (review_id, poi_id, review_text, source_name, rating) VALUES (?,?,?,?,?)",
                "review-1", NEW_ID, "Tot", "google", new java.math.BigDecimal("4.00"));
        jdbc.update(
                "INSERT INTO apps.srv_poi_amenity (poi_id, business_sector, category_group, amenity_group, amenity, lang, category_group_label, amenity_group_label, amenity_label) VALUES (?,?,?,?,?,?,?,?,?)",
                NEW_ID, "attraction", "parking", "access", "parking", "vi", "Bãi đỗ xe", "Tiếp cận", "Đỗ xe");
    }

    @Test
    @DisplayName("mọi endpoint trả cùng data cho poi_id cũ và mới")
    void everyPoiEndpointReturnsSameDataForLegacyAndNewId() throws Exception {
        assertThat(okData("GET", "/api/v1/pois/" + OLD_ID + "/gallery", null))
                .isEqualTo(okData("GET", "/api/v1/pois/" + NEW_ID + "/gallery", null));
        assertSame("GET", "/api/v1/pois/" + OLD_ID + "/reviews", "/api/v1/pois/" + NEW_ID + "/reviews", null, "data", "rating_summary");
        JsonNode oldExp = okData("GET", "/api/v1/pois/" + OLD_ID + "/experiences?lang=vi", null);
        JsonNode newExp = okData("GET", "/api/v1/pois/" + NEW_ID + "/experiences?lang=vi", null);
        assertThat(oldExp.path("items")).hasSize(1);
        assertThat(oldExp).isEqualTo(newExp);
        JsonNode oldInfo = okData("GET", "/api/v1/pois/" + OLD_ID + "/practical_info?lang=vi", null);
        JsonNode newInfo = okData("GET", "/api/v1/pois/" + NEW_ID + "/practical_info?lang=vi", null);
        assertThat(oldInfo.get("id").asText()).isEqualTo(OLD_ID);
        assertThat(newInfo.get("id").asText()).isEqualTo(NEW_ID);
        assertThat(oldInfo.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(newInfo.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(without(oldInfo, "id")).isEqualTo(without(newInfo, "id"));
        assertThat(okData("GET", "/api/v1/pois/" + OLD_ID + "/amenities", null))
                .isEqualTo(okData("GET", "/api/v1/pois/" + NEW_ID + "/amenities", null));
        JsonNode oldCompact = okData("POST", "/api/v1/pois/compact", "{\"ids\":[\"" + OLD_ID + "\"],\"lang\":\"vi\"}");
        JsonNode newCompact = okData("POST", "/api/v1/pois/compact", "{\"ids\":[\"" + NEW_ID + "\"],\"lang\":\"vi\"}");
        assertThat(oldCompact.get(0).path("description").asText()).isEqualTo("Mo ta");
        assertThat(oldCompact).isEqualTo(newCompact);
        JsonNode oldPost = okData("POST", "/api/v1/pois/practical_info?lang=vi", "{\"ids\":[\"" + OLD_ID + "\"]}").get(0);
        JsonNode newPost = okData("POST", "/api/v1/pois/practical_info?lang=vi", "{\"ids\":[\"" + NEW_ID + "\"]}").get(0);
        assertThat(oldPost.get("id").asText()).isEqualTo(OLD_ID);
        assertThat(newPost.get("id").asText()).isEqualTo(NEW_ID);
        assertThat(oldPost.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(newPost.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(without(oldPost, "id")).isEqualTo(without(newPost, "id"));
    }

    @Test
    @DisplayName("id cũ không resolve thì xử lý như id mới không tồn tại")
    void unresolvedLegacyIdBehavesAsUnknownId() throws Exception {
        insertMap("missing-evidence", NEW_ID, "MISSING_EVIDENCE");
        mockMvc.perform(auth(get("/api/v1/pois/missing-evidence/practical_info"))).andExpect(status().isNotFound());
        mockMvc.perform(auth(get("/api/v1/pois/absent-id/practical_info"))).andExpect(status().isNotFound());
        assertThat(okData("GET", "/api/v1/pois/missing-evidence/gallery", null)).isEmpty();
        assertThat(okData("GET", "/api/v1/pois/absent-id/gallery", null)).isEmpty();
        assertThat(okData("POST", "/api/v1/pois/practical_info", "{\"ids\":[\"missing-evidence\"]}")).isEmpty();
        assertThat(okData("POST", "/api/v1/pois/practical_info", "{\"ids\":[\"absent-id\"]}")).isEmpty();
    }

    @Test
    @DisplayName("id đã là poi_id mới thì không đổi theo dòng map")
    void newIdWinsWhenLegacyRowEqualsExistingPoiId() throws Exception {
        insertInfo("shared", "Keep", "google", null);
        insertInfo("other", "Other", "partner", null);
        insertMap("shared", "other", "OK");
        JsonNode data = okData("GET", "/api/v1/pois/shared/practical_info", null);
        assertThat(data.get("id").asText()).isEqualTo("shared");
        assertThat(data.get("poi_id").asText()).isEqualTo("shared");
        assertThat(data.get("name").asText()).isEqualTo("Keep");
    }

    @Test
    @DisplayName("POST trả một phần tử cho mỗi id nhập của cùng một POI")
    void postReturnsOneElementPerInputIdOfSamePoi() throws Exception {
        JsonNode body = okBody("POST", "/api/v1/pois/practical_info",
                "{\"ids\":[\"" + OLD_ID + "\",\"" + NEW_ID + "\"]}");
        assertThat(body.get("data")).hasSize(2);
        assertThat(body.get("data").get(0).get("id").asText()).isEqualTo(OLD_ID);
        assertThat(body.get("data").get(1).get("id").asText()).isEqualTo(NEW_ID);
        assertThat(body.get("data").get(0).get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(body.get("data").get(1).get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(body.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(2);
    }

    @Test
    @DisplayName("POST không required_fields thì mỗi phần tử khớp GET data")
    void postWithoutRequiredFieldsEqualsGetDataPerItem() throws Exception {
        JsonNode getData = okData("GET", "/api/v1/pois/" + NEW_ID + "/practical_info", null);
        JsonNode postData = okData("POST", "/api/v1/pois/practical_info", "{\"ids\":[\"" + NEW_ID + "\"]}");
        assertThat(postData).hasSize(1);
        assertThat(postData.get(0)).isEqualTo(getData);
    }

    @Test
    @DisplayName("required_fields chỉ trả khóa đã chọn theo thứ tự detail")
    void postRequiredFieldsReturnsOnlySelectedKeysInCanonicalOrder() throws Exception {
        JsonNode item = okData("POST", "/api/v1/pois/practical_info?required_fields=phone,id",
                "{\"ids\":[\"" + NEW_ID + "\"]}").get(0);
        assertThat(item.fieldNames()).toIterable().containsExactly("id", "phone");
        assertThat(item.get("phone").isNull()).isTrue();
    }

    @Test
    @DisplayName("source và poi_name lọc không phân biệt hoa thường và escape LIKE")
    void postFiltersBySourceAndPoiNameCaseInsensitiveEscaped() throws Exception {
        insertInfo("pct", "100%_Cafe", "Partner", null);
        insertInfo("wide", "100X Cafe", "partner", null);
        insertInfo("pctg", "100%_cafe g", "google", null);
        MvcResult result = mockMvc.perform(auth(post("/api/v1/pois/practical_info")
                        .contentType(MediaType.APPLICATION_JSON)
                        .param("source", "partner")
                        .content("{\"poi_name\":\"100%_CAFE\"}")))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode data = objectMapper.readTree(result.getResponse().getContentAsString()).get("data");
        assertThat(data).hasSize(1);
        assertThat(data.get(0).get("id").asText()).isEqualTo("pct");
    }

    @Test
    @DisplayName("POST hợp ids và poi_name, không lấy giao")
    void postReturnsUnionOfIdsAndBodyPoiName() throws Exception {
        insertInfo("pct", "100%_Cafe", "partner", null);
        insertInfo("wide", "100X Cafe", "partner", null);
        insertInfo("outside", "100%_Outside", "partner", null);
        JsonNode body = okBody("POST", "/api/v1/pois/practical_info",
                "{\"ids\":[\"wide\"],\"poi_name\":\"100%_cAFE\"}");
        assertThat(body.get("data")).extracting(node -> node.get("id").asText()).containsExactlyInAnyOrder("pct", "wide");
        assertThat(body.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(2);
    }

    @Test
    @DisplayName("hợp gộp trùng và phân trang trên tập đã hợp")
    void postUnionDedupesOverlapAndPagesOverUnion() throws Exception {
        insertInfo("pct", "100%_Cafe", "partner", null);
        insertInfo("wide", "100X Cafe", "partner", null);
        JsonNode body = okBody("POST", "/api/v1/pois/practical_info?sort_field=name&sort_order=asc&size=1&page=1",
                "{\"ids\":[\"pct\",\"" + OLD_ID + "\"],\"poi_name\":\"cafe\"}");
        assertThat(body.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(3);
        assertThat(body.get("data")).hasSize(1);
        assertThat(body.get("data").get(0).get("id").asText()).isEqualTo("wide");
    }

    @Test
    @DisplayName("poi_name khớp dấu gạch chéo ngược và dấu than đúng ký tự")
    void postBodyPoiNameMatchesBackslashAndBangLiterally() throws Exception {
        insertInfo("bs", "A\\B", "partner", null);
        insertInfo("plain", "AB", "partner", null);
        insertInfo("bang", "A!B", "partner", null);
        JsonNode slash = okData("POST", "/api/v1/pois/practical_info", "{\"poi_name\":\"\\\\\"}");
        assertThat(slash).extracting(node -> node.get("id").asText()).containsExactly("bs");
        JsonNode mark = okData("POST", "/api/v1/pois/practical_info", "{\"poi_name\":\"!\"}");
        assertThat(mark).extracting(node -> node.get("id").asText()).containsExactly("bang");
    }

    @Test
    @DisplayName("query poi_name không còn lọc")
    void postQueryPoiNameNoLongerFilters() throws Exception {
        insertInfo("pct", "100%_Cafe", "partner", null);
        insertInfo("wide", "100X Cafe", "partner", null);
        String ids = "{\"ids\":[\"pct\",\"wide\"]}";
        MvcResult withQuery = mockMvc.perform(auth(post("/api/v1/pois/practical_info")
                        .contentType(MediaType.APPLICATION_JSON)
                        .param("poi_name", "100%_")
                        .content(ids)))
                .andExpect(status().isOk())
                .andReturn();
        MvcResult without = mockMvc.perform(auth(post("/api/v1/pois/practical_info")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(ids)))
                .andExpect(status().isOk())
                .andReturn();
        JsonNode queried = objectMapper.readTree(withQuery.getResponse().getContentAsString()).get("data");
        JsonNode plain = objectMapper.readTree(without.getResponse().getContentAsString()).get("data");
        assertThat(queried).isEqualTo(plain);
        assertThat(queried).hasSize(2);
    }

    @Test
    @DisplayName("sort desc đưa null xuống cuối")
    void sortDescKeepsNullsLast() throws Exception {
        insertInfo("named-b", "Mango", "partner", null);
        insertInfo("named-a", "Alpha", "partner", null);
        insertInfo("named-null", null, "partner", null);
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?sort_field=name&sort_order=desc&size=10",
                "{\"ids\":[\"named-b\",\"named-a\",\"named-null\"]}");
        assertThat(data).hasSize(3);
        assertThat(data.get(0).get("name").asText()).isEqualTo("Mango");
        assertThat(data.get(1).get("name").asText()).isEqualTo("Alpha");
        assertThat(data.get(2).get("name").isNull()).isTrue();
    }

    @Test
    @DisplayName("meta.pagination cùng hình reviews")
    void postPaginationMetaMatchesReviewsShape() throws Exception {
        insertInfo("second", "Second", "partner", null);
        JsonNode page = okBody("POST", "/api/v1/pois/practical_info?page=0&size=1",
                "{\"ids\":[\"" + NEW_ID + "\",\"second\"]}").get("meta").get("pagination");
        assertThat(page.fieldNames()).toIterable().containsExactlyInAnyOrder(
                "type", "page", "per_page", "total_items", "total_pages", "has_next", "has_prev");
        assertThat(page.get("type").asText()).isEqualTo("offset");
        assertThat(page.get("per_page").asInt()).isEqualTo(1);
        assertThat(page.get("total_items").asInt()).isEqualTo(2);
        assertThat(page.get("has_next").asBoolean()).isTrue();
        assertThat(page.get("has_prev").asBoolean()).isFalse();
    }

    @Test
    @DisplayName("POST tối đa 3 câu SQL")
    void postUsesAtMostThreeStatements() throws Exception {
        CountingStatementInspector.reset();
        okData("POST", "/api/v1/pois/practical_info", "{\"ids\":[\"" + OLD_ID + "\"]}");
        assertThat(CountingStatementInspector.COUNT.get()).isBetween(1, 3);
        assertThat(CountingStatementInspector.SQL).allSatisfy(sql -> assertThat(placeholderCount(sql)).isLessThanOrEqualTo(100));
    }

    @Test
    @DisplayName("120 id vẫn tối đa 3 câu SQL và dùng ANY")
    void postOneHundredTwentyIdsStaysWithinStatementAndInLimits() throws Exception {
        StringBuilder ids = new StringBuilder("{\"ids\":[\"" + NEW_ID + "\"");
        for (int i = 0; i < 119; i++) {
            ids.append(",\"missing-").append(i).append('"');
        }
        ids.append("]}");
        CountingStatementInspector.reset();
        JsonNode data = okData("POST", "/api/v1/pois/practical_info", ids.toString());
        assertThat(data).hasSize(1);
        assertThat(CountingStatementInspector.COUNT.get()).isBetween(1, 3);
        assertThat(CountingStatementInspector.SQL).noneMatch(sql -> sql.contains("@>"));
        assertThat(CountingStatementInspector.SQL).anyMatch(sql -> sql.toLowerCase().contains("= any (cast("));
        assertThat(CountingStatementInspector.SQL).allSatisfy(sql -> assertThat(placeholderCount(sql)).isLessThanOrEqualTo(100));
    }

    @Test
    @DisplayName("GET practical info tối đa 3 câu SQL, id lạ đúng 1 câu và 404")
    void getPracticalInfoUsesAtMostThreeStatements() throws Exception {
        CountingStatementInspector.reset();
        okData("GET", "/api/v1/pois/" + OLD_ID + "/practical_info", null);
        assertThat(CountingStatementInspector.COUNT.get()).isBetween(1, 3);
        CountingStatementInspector.reset();
        mockMvc.perform(auth(get("/api/v1/pois/absent-id/practical_info"))).andExpect(status().isNotFound());
        assertThat(CountingStatementInspector.COUNT.get()).isEqualTo(1);
    }

    @Test
    @DisplayName("required_fields không cần lang hay cover thì đúng 1 câu SQL")
    void postFieldsWithoutLangOrCoverUseOneStatement() throws Exception {
        CountingStatementInspector.reset();
        okData("POST", "/api/v1/pois/practical_info?required_fields=id,name", "{\"ids\":[\"" + NEW_ID + "\"]}");
        assertThat(CountingStatementInspector.COUNT.get()).isEqualTo(1);
    }

    @Test
    @DisplayName("trang quá cuối vẫn giữ total_items")
    void postPastLastPageKeepsTotalItems() throws Exception {
        insertInfo("second", "Second", "partner", null);
        JsonNode body = okBody("POST", "/api/v1/pois/practical_info?page=5&size=1",
                "{\"ids\":[\"" + NEW_ID + "\",\"second\"]}");
        assertThat(body.get("data")).isEmpty();
        assertThat(body.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(2);
    }

    @Test
    @DisplayName("hai legacy cùng POI lấy lang của từng id")
    void postTwoLegacyIdsOfSamePoiUseTheirOwnLang() throws Exception {
        insertMap("legacy-en", NEW_ID, "OK", "en");
        jdbc.update("UPDATE apps.srv_poi_multi_lang SET description = ?, time_to_spend = ?, cost = ?, best_time = ? WHERE poi_id = ? AND lang = ?",
                "vi", label("vi"), label("vi"), label("vi"), NEW_ID, "vi");
        insertLang("en", "en");
        for (String requestLang : List.of("vi", "en")) {
            JsonNode data = okData("POST", "/api/v1/pois/practical_info?lang=" + requestLang,
                    "{\"ids\":[\"" + OLD_ID + "\",\"legacy-en\"]}");
            assertThat(data).hasSize(2);
            assertLang(data.get(0), "legacy-en", "en");
            assertLang(data.get(1), OLD_ID, "vi");
        }
    }

    @Test
    @DisplayName("legacy dùng lang của map, poi_id mới dùng lang request")
    void postLegacyAndNewIdUseMapLangAndRequestLang() throws Exception {
        insertMap("legacy-vi", NEW_ID, "OK", "vi");
        insertLang("en", "English");
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?lang=en",
                "{\"ids\":[\"legacy-vi\",\"" + NEW_ID + "\"]}");
        assertThat(data.get(0).get("id").asText()).isEqualTo("legacy-vi");
        assertThat(data.get(0).get("description").asText()).isEqualTo("Mo ta");
        assertThat(data.get(1).get("id").asText()).isEqualTo(NEW_ID);
        assertThat(data.get(1).get("description").asText()).isEqualTo("English");
    }

    @Test
    @DisplayName("legacy thiếu dòng đúng lang thì fallback en")
    void postLegacyWithoutLangRowFallsBackToEn() throws Exception {
        insertMap("legacy-ko", NEW_ID, "OK", "ko");
        insertLang("en", "English");
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?lang=vi",
                "{\"ids\":[\"legacy-ko\"]}");
        assertThat(data.get(0).get("description").asText()).isEqualTo("English");
    }

    @Test
    @DisplayName("POST chỉ poi_name thì id bằng poi_id")
    void postNameOnlyReturnsIdEqualToPoiId() throws Exception {
        JsonNode data = okData("POST", "/api/v1/pois/practical_info", "{\"poi_name\":\"Sample Cafe\"}");
        assertThat(data).hasSize(1);
        assertThat(data.get(0).get("id").asText()).isEqualTo(NEW_ID);
        assertThat(data.get(0).get("poi_id").asText()).isEqualTo(NEW_ID);
    }

    @Test
    @DisplayName("hợp ids và tên không thêm phần tử tên cho POI đã resolve")
    void postIdsAndNameDoNotRepeatPoiResolvedFromLegacy() throws Exception {
        insertInfo("other", "Other Cafe", "partner", null);
        insertLang("en", "English");
        jdbc.update("INSERT INTO apps.srv_poi_multi_lang (poi_id, lang, description) VALUES (?,?,?)",
                "other", "en", "Other en");
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?lang=en",
                "{\"ids\":[\"" + OLD_ID + "\"],\"poi_name\":\"cafe\"}");
        assertThat(data).extracting(node -> node.get("id").asText()).containsExactly(OLD_ID, "other");
        assertThat(data.get(0).get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(data.get(0).get("description").asText()).isEqualTo("Mo ta");
        assertThat(data.get(1).get("poi_id").asText()).isEqualTo("other");
        assertThat(data.get(1).get("description").asText()).isEqualTo("Other en");
    }

    @Test
    @DisplayName("phân trang đếm phần tử của cùng một POI")
    void postPagesOverElementsOfOnePoi() throws Exception {
        insertMap("legacy-b", NEW_ID, "OK", "en");
        JsonNode first = okBody("POST", "/api/v1/pois/practical_info?size=1&page=0",
                "{\"ids\":[\"" + OLD_ID + "\",\"legacy-b\"]}");
        JsonNode second = okBody("POST", "/api/v1/pois/practical_info?size=1&page=1",
                "{\"ids\":[\"" + OLD_ID + "\",\"legacy-b\"]}");
        JsonNode past = okBody("POST", "/api/v1/pois/practical_info?size=1&page=2",
                "{\"ids\":[\"" + OLD_ID + "\",\"legacy-b\"]}");
        assertThat(first.get("data").get(0).get("id").asText()).isEqualTo("legacy-b");
        assertThat(second.get("data").get(0).get("id").asText()).isEqualTo(OLD_ID);
        assertThat(past.get("data")).isEmpty();
        assertThat(first.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(2);
        assertThat(past.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(2);
    }

    @Test
    @DisplayName("sort id giảm dần vẫn xếp id nhập tăng dần khi cùng poi_id")
    void postSortIdDescBreaksTiesByInputIdAscending() throws Exception {
        insertMap("m-legacy", NEW_ID, "OK", "en");
        insertMap("a-legacy", NEW_ID, "OK", "ko");
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?sort_field=id&sort_order=desc",
                "{\"ids\":[\"m-legacy\",\"a-legacy\"]}");
        assertThat(data).extracting(node -> node.get("id").asText()).containsExactly("a-legacy", "m-legacy");
        assertThat(data.get(0).get("poi_id").asText()).isEqualTo(NEW_ID);
    }

    @Test
    @DisplayName("id nhập lặp chỉ tính một lần")
    void postDuplicateInputIdCountsOnce() throws Exception {
        JsonNode body = okBody("POST", "/api/v1/pois/practical_info",
                "{\"ids\":[\"" + OLD_ID + "\",\"" + OLD_ID + "\"]}");
        assertThat(body.get("data")).hasSize(1);
        assertThat(body.get("meta").get("pagination").get("total_items").asInt()).isEqualTo(1);
    }

    @Test
    @DisplayName("bỏ legacy tới POI đã xóa hoặc bị lọc source")
    void postDropsDeletedAndSourceFilteredLegacyTargets() throws Exception {
        jdbc.update("INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, deleted_at) VALUES (?,?,?,now())",
                "gone", "Gone", "partner");
        insertInfo("google-poi", "Google", "google", null);
        insertMap("legacy-gone", "gone", "OK", "vi");
        insertMap("legacy-google", "google-poi", "OK", "en");
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?source=partner",
                "{\"ids\":[\"legacy-gone\",\"legacy-google\",\"" + OLD_ID + "\"]}");
        assertThat(data).extracting(node -> node.get("id").asText()).containsExactly(OLD_ID);
    }

    @Test
    @DisplayName("GET echo id path và dùng lang của legacy")
    void getLegacyIdEchoesPathIdAndUsesMapLang() throws Exception {
        insertLang("en", "English");
        JsonNode data = okData("GET", "/api/v1/pois/" + OLD_ID + "/practical_info?lang=en", null);
        assertThat(data.get("id").asText()).isEqualTo(OLD_ID);
        assertThat(data.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(data.get("description").asText()).isEqualTo("Mo ta");
    }

    @Test
    @DisplayName("required_fields chỉ poi_id thì đúng 1 câu SQL")
    void postRequiredFieldsPoiIdUsesOneStatement() throws Exception {
        CountingStatementInspector.reset();
        JsonNode data = okData("POST", "/api/v1/pois/practical_info?required_fields=poi_id",
                "{\"ids\":[\"" + OLD_ID + "\"]}");
        assertThat(CountingStatementInspector.COUNT.get()).isEqualTo(1);
        assertThat(data.get(0).get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(data.get(0).has("id")).isFalse();
    }

    private static int placeholderCount(String sql) {
        int count = 0;
        for (int i = 0; i < sql.length(); i++) {
            if (sql.charAt(i) == '?') {
                count++;
            }
        }
        return count;
    }

    private void insertInfo(String id, String name, String source, String holiday) {
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, holiday_exceptions) VALUES (?,?,?,?)",
                id, name, source, holiday);
    }

    private void insertMap(String legacy, String poiId, String status) {
        insertMap(legacy, poiId, status, "vi");
    }

    private void insertMap(String legacy, String poiId, String status, String lang) {
        jdbc.update(
                "INSERT INTO apps.srv_poi_legacy_id_map (legacy_poi_id, lang, poi_id, poi_id_status) VALUES (?,?,?,?)",
                legacy, lang, poiId, status);
    }

    private void insertLang(String lang, String description) {
        String label = label(description);
        jdbc.update(
                "INSERT INTO apps.srv_poi_multi_lang (poi_id, lang, description, time_to_spend, cost, best_time) VALUES (?,?,?,?,?,?)",
                NEW_ID, lang, description, label, label, label);
    }

    private static String label(String text) {
        return "{\"label\":\"L\",\"text\":\"" + text + "\"}";
    }

    private static void assertLang(JsonNode item, String id, String text) {
        assertThat(item.get("id").asText()).isEqualTo(id);
        assertThat(item.get("poi_id").asText()).isEqualTo(NEW_ID);
        assertThat(item.get("description").asText()).isEqualTo(text);
        assertThat(item.get("time_to_spend").get("value").asText()).isEqualTo(text);
        assertThat(item.get("cost").get("value").asText()).isEqualTo(text);
        assertThat(item.get("best_time").get("value").asText()).isEqualTo(text);
    }

    private static com.fasterxml.jackson.databind.node.ObjectNode without(JsonNode node, String field) {
        com.fasterxml.jackson.databind.node.ObjectNode copy = node.deepCopy();
        copy.remove(field);
        return copy;
    }

    private org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder auth(
            org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder builder) {
        return builder.header(HttpHeaders.AUTHORIZATION, "Bearer " + token);
    }

    private JsonNode okData(String method, String path, String json) throws Exception {
        return okBody(method, path, json).get("data");
    }

    private JsonNode okBody(String method, String path, String json) throws Exception {
        var builder = "POST".equals(method)
                ? post(path).contentType(MediaType.APPLICATION_JSON).content(json)
                : get(path);
        MvcResult result = mockMvc.perform(auth(builder)).andExpect(status().isOk()).andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString());
    }

    private void assertSame(String method, String left, String right, String json, String... fields) throws Exception {
        JsonNode a = okBody(method, left, json);
        JsonNode b = okBody(method, right, json);
        for (String field : fields) {
            assertThat(a.get(field)).isEqualTo(b.get(field));
        }
    }

    @Test
    @DisplayName("cover CDN: ưu tiên info.cover_cdn_url, bỏ qua cdn_url rỗng và fallback gallery qua compact, features, practical_info, gallery")
    void coverRulesAndBlankFilteringEndToEnd() throws Exception {
        String infoWinsId = "poi-info-cdn-wins";
        String twoCoverId = "poi-two-cover";
        String blankCoverId = "poi-blank-cover";
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, business_sector, business_category, is_recommended, cover_id, cover_blob_url, cover_cdn_url, cover_file_id, cover_blur_hash, cover_width_px, cover_height_px, cover_mime_type) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                infoWinsId, "Info CDN Wins", "partner", "attraction", "landmark", true, "info-cover-id", "pois/info-raw.jpg", "https://cdn.example.com/info-cover.jpg", "650745105623310604", "bh-info", 1200, 800, "image/jpeg");
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, business_sector, business_category, is_recommended, cover_id, cover_blob_url, cover_cdn_url) VALUES (?,?,?,?,?,?,?,?,?)",
                twoCoverId, "Two Cover POI", "partner", "attraction", "landmark", true, "info-empty-id", "pois/raw-ignored.jpg", "   ");
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, business_sector, business_category, is_recommended, cover_id, cover_blob_url, cover_cdn_url) VALUES (?,?,?,?,?,?,?,?,?)",
                blankCoverId, "Blank Cover POI", "partner", "attraction", "landmark", true, "info-only-id", "pois/blob-only.jpg", null);
        jdbc.update(
                "INSERT INTO apps.srv_poi_multi_lang (poi_id, lang, description, business_sector_label, business_category_label) VALUES (?,?,?,?,?)",
                twoCoverId, "vi", "Mo ta", "Tham quan", "Di tich");
        jdbc.update(
                "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, display_order, is_cover, is_active, blob_url, cdn_url, file_id, blur_hash, width_px, height_px, mime_type) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                "gal-diff", infoWinsId, 1, true, true, "pois/gal.jpg", "https://cdn.example.com/gal-diff.jpg", "650745105623310605", "bh-gal", 640, 480, "image/png");
        jdbc.update(
                "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, display_order, is_cover, is_active, blob_url, cdn_url, file_id) VALUES (?,?,?,?,?,?,?,?)",
                "legacy-cov", twoCoverId, null, true, true, "pois/legacy.jpg", "https://cdn.example.com/legacy.jpg", "646979679038773133");
        jdbc.update(
                "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, display_order, is_cover, is_active, blob_url, cdn_url, file_id, blur_hash, width_px, height_px, mime_type) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                "node-cov", twoCoverId, 1, true, true, "pois/node.jpg", "https://cdn.example.com/node.jpg", "646979679038773134", "bh-node", 1024, 768, "image/webp");
        jdbc.update(
                "INSERT INTO apps.srv_poi_media_gallery (media_id, poi_id, display_order, is_cover, is_active, blob_url, cdn_url) VALUES (?,?,?,?,?,?,?)",
                "blank-cov", blankCoverId, 1, true, true, "pois/blob-only.jpg", "  ");

        JsonNode compact = okData("POST", "/api/v1/pois/compact",
                "{\"ids\":[\"" + infoWinsId + "\",\"" + twoCoverId + "\",\"" + blankCoverId + "\"],\"lang\":\"vi\"}");
        java.util.Map<String, JsonNode> compactById = new java.util.HashMap<>();
        for (JsonNode n : compact) {
            compactById.put(n.get("id").asText(), n);
        }
        JsonNode compactInfoWinsCover = compactById.get(infoWinsId).path("cover");
        assertThat(compactInfoWinsCover.get("id").isTextual()).isTrue();
        assertThat(compactInfoWinsCover.path("id").asText()).isEqualTo("650745105623310604");
        assertThat(compactInfoWinsCover.path("media_id").asText()).isEqualTo("info-cover-id");
        assertThat(compactInfoWinsCover.path("cdn_url").asText()).isEqualTo("https://cdn.example.com/info-cover.jpg");
        assertThat(compactInfoWinsCover.has("file_key")).isFalse();
        assertThat(compactInfoWinsCover.has("blob_url")).isFalse();

        JsonNode compactTwoCover = compactById.get(twoCoverId).path("cover");
        assertThat(compactTwoCover.get("id").isTextual()).isTrue();
        assertThat(compactTwoCover.path("id").asText()).isEqualTo("646979679038773134");
        assertThat(compactTwoCover.path("media_id").asText()).isEqualTo("node-cov");
        assertThat(compactTwoCover.path("cdn_url").asText()).isEqualTo("https://cdn.example.com/node.jpg");
        assertThat(compactTwoCover.path("blur_hash").asText()).isEqualTo("bh-node");
        assertThat(compactTwoCover.path("width_px").asInt()).isEqualTo(1024);
        assertThat(compactTwoCover.path("height_px").asInt()).isEqualTo(768);
        assertThat(compactTwoCover.path("mime_type").asText()).isEqualTo("image/webp");
        assertThat(compactById.get(twoCoverId).path("business_tags").path("business_sector_label").asText()).isEqualTo("Tham quan");
        assertThat(compactById.get(twoCoverId).path("business_tags").path("business_category_label").asText()).isEqualTo("Di tich");
        assertThat(compactById.get(twoCoverId).path("business_tags").has("subcategory_tags")).isFalse();
        assertThat(compactById.get(blankCoverId).get("cover").isNull()).isTrue();

        JsonNode features = okData("GET", "/api/v1/pois/features?size=10&lang=vi", null);
        java.util.Map<String, JsonNode> featById = new java.util.HashMap<>();
        for (JsonNode n : features) {
            featById.put(n.get("id").asText(), n);
        }
        assertThat(featById.get(infoWinsId).path("cover").get("id").isTextual()).isTrue();
        assertThat(featById.get(infoWinsId).path("cover").path("id").asText()).isEqualTo("650745105623310604");
        assertThat(featById.get(infoWinsId).path("cover").path("cdn_url").asText()).isEqualTo("https://cdn.example.com/info-cover.jpg");
        assertThat(featById.get(twoCoverId).path("cover").get("id").isTextual()).isTrue();
        assertThat(featById.get(twoCoverId).path("cover").path("id").asText()).isEqualTo("646979679038773134");
        assertThat(featById.get(twoCoverId).path("cover").path("cdn_url").asText()).isEqualTo("https://cdn.example.com/node.jpg");
        assertThat(featById.get(twoCoverId).path("business_tags").has("subcategory_tags")).isFalse();
        assertThat(featById.get(blankCoverId).path("cover").get("id").isNull()).isTrue();
        assertThat(featById.get(blankCoverId).path("cover").get("media_id").isNull()).isTrue();
        assertThat(featById.get(blankCoverId).path("cover").get("cdn_url").isNull()).isTrue();

        JsonNode piInfoWins = okData("GET", "/api/v1/pois/" + infoWinsId + "/practical_info?lang=vi", null);
        assertThat(piInfoWins.path("cover").get("id").isTextual()).isTrue();
        assertThat(piInfoWins.path("cover").path("id").asText()).isEqualTo("650745105623310604");
        assertThat(piInfoWins.path("cover").path("cdn_url").asText()).isEqualTo("https://cdn.example.com/info-cover.jpg");
        JsonNode piTwo = okData("GET", "/api/v1/pois/" + twoCoverId + "/practical_info?lang=vi", null);
        assertThat(piTwo.path("cover").get("id").isTextual()).isTrue();
        assertThat(piTwo.path("cover").path("id").asText()).isEqualTo("646979679038773134");
        assertThat(piTwo.path("cover").path("cdn_url").asText()).isEqualTo("https://cdn.example.com/node.jpg");
        assertThat(piTwo.path("business_tags").path("business_sector_label").asText()).isEqualTo("Tham quan");
        JsonNode piBlank = okData("GET", "/api/v1/pois/" + blankCoverId + "/practical_info?lang=vi", null);
        assertThat(piBlank.get("cover").isNull()).isTrue();

        JsonNode galleryInfoWins = okData("GET", "/api/v1/pois/" + infoWinsId + "/gallery", null);
        assertThat(galleryInfoWins.get(0).get("id").isTextual()).isTrue();
        assertThat(galleryInfoWins.get(0).get("id").asText()).isEqualTo("650745105623310605");

        JsonNode blankGalleryBody = okBody("GET", "/api/v1/pois/" + blankCoverId + "/gallery", null);
        assertThat(blankGalleryBody.path("data")).isEmpty();
        assertThat(blankGalleryBody.path("meta").path("pagination").path("total_items").asInt()).isZero();
    }

    @Test
    @DisplayName("booking fields: GET và POST practical_info (có và không required_fields=booking) trả đúng object booking từ PostgreSQL")
    void bookingFieldsRoundTripThroughGetAndPostPracticalInfo() throws Exception {
        String partnerId = "poi-booking-partner";
        String googleId = "poi-booking-google";
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, source_id, is_bookable, booking_status, booking_method, booking_url) VALUES (?,?,?,?,?,?,?,?)",
                partnerId, "Festival Event", "partner", "partner-booking-src-101", null, "UNBOOKABLE", "REDIRECT", "https://example.com/booking");
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, source_id) VALUES (?,?,?,?)",
                googleId, "Google Place", "google", "ChIJ_BOOKING_SRC_202");

        JsonNode getPartner = okData("GET", "/api/v1/pois/" + partnerId + "/practical_info", null);
        assertThat(getPartner.path("status").get("is_bookable").isNull()).isTrue();
        assertThat(getPartner.path("booking").path("booking_status").asText()).isEqualTo("UNBOOKABLE");
        assertThat(getPartner.path("booking").path("booking_method").asText()).isEqualTo("REDIRECT");
        assertThat(getPartner.path("booking").path("booking_url").asText()).isEqualTo("https://example.com/booking");
        assertThat(getPartner.has("source_id")).isFalse();

        JsonNode getGoogle = okData("GET", "/api/v1/pois/" + googleId + "/practical_info", null);
        assertThat(getGoogle.path("booking").isObject()).isTrue();
        assertThat(getGoogle.path("booking").get("booking_status").isNull()).isTrue();
        assertThat(getGoogle.path("booking").get("booking_method").isNull()).isTrue();
        assertThat(getGoogle.path("booking").get("booking_url").isNull()).isTrue();

        CountingStatementInspector.reset();
        JsonNode postProjected = okData("POST", "/api/v1/pois/practical_info?required_fields=id,booking",
                "{\"ids\":[\"" + partnerId + "\",\"" + googleId + "\"]}");
        assertThat(CountingStatementInspector.COUNT.get()).isEqualTo(1);
        assertThat(postProjected).hasSize(2);
        java.util.Map<String, JsonNode> byId = new java.util.HashMap<>();
        for (JsonNode n : postProjected) {
            byId.put(n.get("id").asText(), n);
        }
        assertThat(byId.get(partnerId).fieldNames()).toIterable().containsExactly("id", "booking");
        assertThat(byId.get(partnerId).path("booking").path("booking_status").asText()).isEqualTo("UNBOOKABLE");
        assertThat(byId.get(partnerId).path("booking").path("booking_method").asText()).isEqualTo("REDIRECT");
        assertThat(byId.get(partnerId).path("booking").path("booking_url").asText()).isEqualTo("https://example.com/booking");
        assertThat(byId.get(googleId).path("booking").get("booking_status").isNull()).isTrue();
        assertThat(byId.get(googleId).path("booking").get("booking_method").isNull()).isTrue();
        assertThat(byId.get(googleId).path("booking").get("booking_url").isNull()).isTrue();
    }

    @Test
    @DisplayName("source_id lưu trên apps.srv_poi_info và map vào entity SrvPoiInfo nhưng không lộ ra bất kỳ REST API nào (D-02)")
    void sourceIdPersistsOnSrvPoiInfoAndStaysOutOfApiResponses() throws Exception {
        String partnerId = "poi-srcid-partner";
        String googleId = "poi-srcid-google";
        String legacyForPartner = "legacy-srcid-partner";
        String partnerSourceId = "  Src-Partner_9901  ";
        String googleSourceId = "ChIJ_TEST_SOURCE_ID_9902";
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, source_id, business_sector, is_recommended) VALUES (?,?,?,?,?,?)",
                partnerId, "Partner Sight", "partner", partnerSourceId, "attraction", true);
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, source_id, business_sector, is_recommended) VALUES (?,?,?,?,?,?)",
                googleId, "Google Sight", "google", googleSourceId, "attraction", true);
        insertMap(legacyForPartner, partnerId, "OK");

        // INV-G & INV-A: verbatim persistence (no trim/case-fold) and nullable default on unseeded rows.
        SrvPoiInfo partnerEntity = srvPoiInfoRepository.findById(partnerId).orElseThrow();
        SrvPoiInfo googleEntity = srvPoiInfoRepository.findById(googleId).orElseThrow();
        SrvPoiInfo unseededEntity = srvPoiInfoRepository.findById(NEW_ID).orElseThrow();
        assertThat(partnerEntity.getSourceId()).isEqualTo(partnerSourceId);
        assertThat(googleEntity.getSourceId()).isEqualTo(googleSourceId);
        assertThat(unseededEntity.getSourceId()).isNull();

        String getPartnerRaw = mockMvc.perform(get("/api/v1/pois/" + partnerId + "/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(getPartnerRaw)
                .contains(partnerId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(partnerSourceId.trim());

        String getLegacyRaw = mockMvc.perform(get("/api/v1/pois/" + legacyForPartner + "/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(getLegacyRaw)
                .contains(legacyForPartner)
                .contains(partnerId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(partnerSourceId.trim());

        String getGoogleRaw = mockMvc.perform(get("/api/v1/pois/" + googleId + "/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(getGoogleRaw)
                .contains(googleId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(googleSourceId);

        String postAllRaw = mockMvc.perform(post("/api/v1/pois/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ids\":[\"" + legacyForPartner + "\",\"" + googleId + "\"]}"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(postAllRaw)
                .contains(legacyForPartner)
                .contains(partnerId)
                .contains(googleId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(partnerSourceId.trim())
                .doesNotContain(googleSourceId);

        String compactRaw = mockMvc.perform(post("/api/v1/pois/compact")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ids\":[\"" + partnerId + "\",\"" + googleId + "\"],\"lang\":\"vi\"}"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(compactRaw)
                .contains(partnerId)
                .contains(googleId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(partnerSourceId.trim())
                .doesNotContain(googleSourceId);

        String featuresRaw = mockMvc.perform(get("/api/v1/pois/features?size=20&lang=vi")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(featuresRaw)
                .contains(partnerId)
                .contains(googleId)
                .doesNotContain("source_id")
                .doesNotContain("sourceId")
                .doesNotContain(partnerSourceId.trim())
                .doesNotContain(googleSourceId);
    }

    @Test
    @DisplayName("partner_id lưu trên apps.srv_poi_info và map vào entity SrvPoiInfo nhưng không lộ ra bất kỳ REST API nào (D-02)")
    void partnerIdPersistsOnSrvPoiInfoAndStaysOutOfApiResponses() throws Exception {
        String partnerPoiId = "poi-partnerid-partner";
        String googlePoiId = "poi-partnerid-google";
        String legacyForPartner = "legacy-partnerid-partner";
        String rawPartnerId = "  Partner-UUID_8801  ";
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, partner_id, business_sector, is_recommended) VALUES (?,?,?,?,?,?)",
                partnerPoiId, "Partner Sight", "partner", rawPartnerId, "attraction", true);
        jdbc.update(
                "INSERT INTO apps.srv_poi_info (poi_id, poi_name, source_name, partner_id, business_sector, is_recommended) VALUES (?,?,?,?,?,?)",
                googlePoiId, "Google Sight", "google", null, "attraction", true);
        insertMap(legacyForPartner, partnerPoiId, "OK");

        SrvPoiInfo partnerEntity = srvPoiInfoRepository.findById(partnerPoiId).orElseThrow();
        SrvPoiInfo googleEntity = srvPoiInfoRepository.findById(googlePoiId).orElseThrow();
        SrvPoiInfo unseededEntity = srvPoiInfoRepository.findById(NEW_ID).orElseThrow();
        assertThat(partnerEntity.getPartnerId()).isEqualTo(rawPartnerId);
        assertThat(googleEntity.getPartnerId()).isNull();
        assertThat(unseededEntity.getPartnerId()).isNull();

        String getPartnerRaw = mockMvc.perform(get("/api/v1/pois/" + partnerPoiId + "/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(getPartnerRaw)
                .contains(partnerPoiId)
                .doesNotContain("partner_id")
                .doesNotContain("partnerId")
                .doesNotContain(rawPartnerId.trim());

        String getLegacyRaw = mockMvc.perform(get("/api/v1/pois/" + legacyForPartner + "/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(getLegacyRaw)
                .contains(legacyForPartner)
                .contains(partnerPoiId)
                .doesNotContain("partner_id")
                .doesNotContain("partnerId")
                .doesNotContain(rawPartnerId.trim());

        String postAllRaw = mockMvc.perform(post("/api/v1/pois/practical_info")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ids\":[\"" + legacyForPartner + "\",\"" + googlePoiId + "\"]}"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(postAllRaw)
                .contains(legacyForPartner)
                .contains(partnerPoiId)
                .contains(googlePoiId)
                .doesNotContain("partner_id")
                .doesNotContain("partnerId")
                .doesNotContain(rawPartnerId.trim());

        String compactRaw = mockMvc.perform(post("/api/v1/pois/compact")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"ids\":[\"" + partnerPoiId + "\",\"" + googlePoiId + "\"],\"lang\":\"vi\"}"))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(compactRaw)
                .contains(partnerPoiId)
                .contains(googlePoiId)
                .doesNotContain("partner_id")
                .doesNotContain("partnerId")
                .doesNotContain(rawPartnerId.trim());

        String featuresRaw = mockMvc.perform(get("/api/v1/pois/features?size=20&lang=vi")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString();
        assertThat(featuresRaw)
                .contains(partnerPoiId)
                .contains(googlePoiId)
                .doesNotContain("partner_id")
                .doesNotContain("partnerId")
                .doesNotContain(rawPartnerId.trim());
    }
}
