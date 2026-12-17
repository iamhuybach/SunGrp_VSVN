package vn.visitvietnam.dataserving.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import lombok.RequiredArgsConstructor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import vn.visitvietnam.dataserving.api.dto.CompactPoiResponse;
import vn.visitvietnam.dataserving.api.dto.PoiAmenityGroupResponse;
import vn.visitvietnam.dataserving.api.dto.PoiExperiencesResponse;
import vn.visitvietnam.dataserving.api.dto.PoiFeatureResponse;
import vn.visitvietnam.dataserving.api.dto.PoiGalleryItemResponse;
import vn.visitvietnam.dataserving.api.dto.PracticalInfoProjection;
import vn.visitvietnam.dataserving.api.dto.PoiPracticalInfoResponse;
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
import vn.visitvietnam.dataserving.service.util.LanguageResolver;
import vn.visitvietnam.dataserving.service.util.StoredJsonParser;
import vn.visitvietnam.dataserving.service.util.SubcategoryTagsParser;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Service hợp nhất quản lý toàn bộ logic nghiệp vụ đọc dữ liệu POI.
 */
@Service
@RequiredArgsConstructor
public class PoiService {

    private static final Logger log = LoggerFactory.getLogger(PoiService.class);
    private static final ObjectMapper DESTINATION_JSON = JsonMapper.builder()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .build();
    private static final Pattern SECTOR = Pattern.compile("^[a-z0-9_]{1,64}$");
    private static final List<String> DEFAULT_SECTORS = List.of("attraction", "f_n_b", "event", "tour_n_activities");

    private final SrvPoiInfoRepository poiInfoRepository;
    private final SrvPoiMediaGalleryRepository mediaGalleryRepository;
    private final SrvPoiMultiLangRepository multiLangRepository;
    private final SrvPoiReviewRepository reviewRepository;
    private final SrvPoiAmenityRepository amenityRepository;
    private final PoiIdResolver poiIdResolver;
    private final SrvPoiLegacyIdMapRepository legacyIdMapRepository;

    public record ReviewsPage(PageResponse<PoiReviewItemResponse> page, List<PoiReviewItemResponse.RatingSummary> ratingSummary) {}

    public record PracticalInfoPage(List<Object> items, long total) {}

    public record FeaturePage(List<PoiFeatureResponse> items, long total) {}

    private record ResolvedCover(
            String id,
            String mediaId,
            String cdnUrl,
            String blurHash,
            Integer widthPx,
            Integer heightPx,
            String mimeType) {}

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public List<CompactPoiResponse> getCompactPois(List<String> ids, String targetLang) {
        String lang = blankToDefault(targetLang);
        List<String> resolvedIds = poiIdResolver.resolveAll(ids).values().stream().distinct().toList();
        if (resolvedIds.isEmpty()) {
            return List.of();
        }
        List<SrvPoiInfo> pois = poiInfoRepository.findAll(
                PoiSpecifications.filter(resolvedIds),
                Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("poiId")));
        if (pois.isEmpty()) {
            return List.of();
        }
        Map<String, Map<String, SrvPoiMultiLang>> multiLangByPoi = loadLangs(pois.stream().map(SrvPoiInfo::getPoiId).toList(), lang);
        Map<String, ResolvedCover> covers = resolveCovers(pois);
        return pois.stream()
                .map(poi -> mapToCompactResponse(poi, lang, multiLangByPoi.get(poi.getPoiId()), covers.get(poi.getPoiId())))
                .toList();
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public PageResponse<PoiGalleryItemResponse> getGallery(String poiId, int page, int size) {
        String resolved = poiIdResolver.resolve(poiId);
        Page<SrvPoiMediaGallery> mediaPage = mediaGalleryRepository.findActivePageByPoiId(resolved, PageRequest.of(page, size));
        List<PoiGalleryItemResponse> items = mediaPage.getContent().stream()
                .map(m -> new PoiGalleryItemResponse(
                        m.getFileId(),
                        m.getMediaId(),
                        m.getCdnUrl(),
                        m.getBlurHash(),
                        m.getWidthPx(),
                        m.getHeightPx(),
                        m.getMimeType(),
                        m.getDisplayOrder()))
                .toList();
        return PageResponse.of(items, page, size, mediaPage.getTotalElements());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public ReviewsPage getReviews(String poiId, int page, int size) {
        String resolved = poiIdResolver.resolve(poiId);
        Sort sort = Sort.by(Sort.Order.desc("reviewDate"), Sort.Order.asc("reviewId"));
        Page<SrvPoiReview> reviewPage = reviewRepository.findByPoiIdAndDeletedAtIsNull(resolved, PageRequest.of(page, size, sort));
        List<PoiReviewItemResponse> items = reviewPage.getContent().stream().map(this::mapReview).toList();
        SrvPoiReview summarySource = null;
        if (!reviewPage.getContent().isEmpty()) {
            summarySource = reviewPage.getContent().getFirst();
        } else if (reviewPage.getTotalElements() > 0) {
            Page<SrvPoiReview> first = reviewRepository.findByPoiIdAndDeletedAtIsNull(
                    resolved, PageRequest.of(0, 1, Sort.by("reviewId")));
            if (!first.getContent().isEmpty()) {
                summarySource = first.getContent().getFirst();
            }
        }
        List<PoiReviewItemResponse.RatingSummary> summary = summarySource == null
                ? List.of()
                : List.of(new PoiReviewItemResponse.RatingSummary(
                        summarySource.getRatingCount(),
                        summarySource.getRatingOverall() == null ? null : summarySource.getRatingOverall().doubleValue()));
        return new ReviewsPage(PageResponse.of(items, page, size, reviewPage.getTotalElements()), summary);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public FeaturePage getFeatures(List<String> sectors, BigDecimal minRating, int minReviewCount, String ratingSource,
            String targetLang, int page, int size) {
        List<String> normalized = normalizeSectors(sectors);
        String source = ratingSource == null || ratingSource.isBlank() ? "" : ratingSource.trim().toLowerCase();
        String csv = String.join(",", normalized);
        long total = poiInfoRepository.countFeatures(csv, minRating, minReviewCount, source);
        List<String> ids = poiInfoRepository.findFeatureIds(csv, minRating, minReviewCount, source, size, (long) page * size);
        if (ids.isEmpty()) {
            return new FeaturePage(List.of(), total);
        }
        Map<String, SrvPoiInfo> byId = poiInfoRepository.findAllById(ids).stream()
                .filter(poi -> poi.getDeletedAt() == null)
                .collect(Collectors.toMap(SrvPoiInfo::getPoiId, poi -> poi));
        List<SrvPoiInfo> orderedPois = new ArrayList<>(ids.size());
        for (String id : ids) {
            SrvPoiInfo poi = byId.get(id);
            if (poi != null) {
                orderedPois.add(poi);
            }
        }
        if (orderedPois.isEmpty()) {
            return new FeaturePage(List.of(), total);
        }
        String lang = blankToDefault(targetLang);
        List<String> liveIds = orderedPois.stream().map(SrvPoiInfo::getPoiId).toList();
        Map<String, Map<String, SrvPoiMultiLang>> langs = loadLangs(liveIds, lang);
        Map<String, ResolvedCover> covers = resolveCovers(orderedPois);
        List<PoiFeatureResponse> items = new ArrayList<>(orderedPois.size());
        for (SrvPoiInfo poi : orderedPois) {
            items.add(mapFeature(poi, lang, langs.get(poi.getPoiId()), covers.get(poi.getPoiId())));
        }
        return new FeaturePage(items, total);
    }

    @Transactional(readOnly = true)
    public PoiExperiencesResponse getExperiences(String poiId, String targetLang) {
        String resolved = poiIdResolver.resolve(poiId);
        String lang = blankToDefault(targetLang);
        Map<String, SrvPoiMultiLang> rows = loadLangs(List.of(resolved), lang).getOrDefault(resolved, Map.of());
        List<SrvPoiMultiLang> candidates = new ArrayList<>();
        if (rows.get(lang) != null) {
            candidates.add(rows.get(lang));
        }
        if (!lang.equals(LanguageResolver.DEFAULT_LANG) && rows.get(LanguageResolver.DEFAULT_LANG) != null) {
            candidates.add(rows.get(LanguageResolver.DEFAULT_LANG));
        }
        for (SrvPoiMultiLang row : candidates) {
            List<StoredJsonParser.ExperienceDraft> drafts = StoredJsonParser.experiences(resolved, row.getExperience());
            if (!drafts.isEmpty()) {
                String source = row.getSourceName();
                return new PoiExperiencesResponse(drafts.stream()
                        .map(item -> new PoiExperiencesResponse.Item(item.title(), item.description(), source, item.keyword()))
                        .toList());
            }
        }
        return new PoiExperiencesResponse(List.of());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public PoiPracticalInfoResponse getPracticalInfo(String poiId, String targetLang) {
        List<SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow> rows = legacyIdMapRepository
                .findPracticalInfoPage(List.of(poiId), null, null, null, false, 1, 0).rows();
        if (rows.isEmpty()) {
            throw new ResourceNotFoundException("POI not found with id: " + poiId);
        }
        return assemble(rows, blankToDefault(targetLang), EnumSet.allOf(PracticalInfoQuery.Field.class)).getFirst();
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public PracticalInfoPage searchPracticalInfo(PracticalInfoQuery query) {
        boolean project = query.fields() != null && !query.fields().isEmpty();
        EnumSet<PracticalInfoQuery.Field> selected = project
                ? query.fields()
                : EnumSet.allOf(PracticalInfoQuery.Field.class);
        SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoSlice slice = legacyIdMapRepository.findPracticalInfoPage(
                query.ids(),
                query.source(),
                query.poiName(),
                query.sortField() == null ? null : query.sortField().column(),
                query.direction() == Sort.Direction.DESC,
                query.size(),
                (long) query.page() * query.size());
        if (slice.rows().isEmpty()) {
            return new PracticalInfoPage(List.of(), slice.total());
        }
        List<Object> items = new ArrayList<>(slice.rows().size());
        for (PoiPracticalInfoResponse dto : assemble(slice.rows(), blankToDefault(query.lang()), selected)) {
            items.add(project ? PracticalInfoProjection.select(dto, selected) : dto);
        }
        return new PracticalInfoPage(items, slice.total());
    }

    private List<PoiPracticalInfoResponse> assemble(
            List<SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow> rows, String lang,
            EnumSet<PracticalInfoQuery.Field> selected) {
        List<String> ids = rows.stream().map(row -> row.info().getPoiId()).distinct().toList();
        boolean loadLang = selected.contains(PracticalInfoQuery.Field.DESCRIPTION)
                || selected.contains(PracticalInfoQuery.Field.TIME_TO_SPEND)
                || selected.contains(PracticalInfoQuery.Field.COST)
                || selected.contains(PracticalInfoQuery.Field.BEST_TIME)
                || selected.contains(PracticalInfoQuery.Field.BUSINESS_TAGS);
        Map<String, Map<String, SrvPoiMultiLang>> langs = Map.of();
        if (loadLang) {
            int blankLegacy = 0;
            Set<String> wanted = new LinkedHashSet<>();
            for (SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow row : rows) {
                if (row.fromLegacy() && (row.legacyLang() == null || row.legacyLang().isBlank())) {
                    blankLegacy++;
                }
                wanted.add(effectiveLang(row, lang));
            }
            wanted.add(LanguageResolver.DEFAULT_LANG);
            if (blankLegacy > 0) {
                log.warn("practical_info_legacy_lang_missing count={}", blankLegacy);
            }
            langs = loadLangs(ids, wanted);
        }
        Map<String, ResolvedCover> covers = selected.contains(PracticalInfoQuery.Field.COVER)
                ? resolveCovers(rows.stream().map(SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow::info).toList())
                : Map.of();
        List<PoiPracticalInfoResponse> out = new ArrayList<>(rows.size());
        for (SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow row : rows) {
            SrvPoiInfo poi = row.info();
            ResolvedCover resolvedCover = covers.get(poi.getPoiId());
            PoiPracticalInfoResponse.Cover cover = resolvedCover == null
                    ? null
                    : new PoiPracticalInfoResponse.Cover(
                            resolvedCover.id(),
                            resolvedCover.mediaId(),
                            resolvedCover.cdnUrl(),
                            resolvedCover.blurHash(),
                            resolvedCover.widthPx(),
                            resolvedCover.heightPx(),
                            resolvedCover.mimeType());
            out.add(buildPracticalInfo(
                    row, langs.getOrDefault(poi.getPoiId(), Map.of()), effectiveLang(row, lang), cover, selected));
        }
        return out;
    }

    /** lang của id cũ lấy từ map. Map trống lang thì vi. */
    private static String effectiveLang(SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow row, String requestLang) {
        return row.fromLegacy() ? blankToDefault(row.legacyLang()) : requestLang;
    }

    private PoiPracticalInfoResponse buildPracticalInfo(
            SrvPoiLegacyIdMapRepositoryCustom.PracticalInfoRow row,
            Map<String, SrvPoiMultiLang> rows,
            String lang,
            PoiPracticalInfoResponse.Cover cover,
            EnumSet<PracticalInfoQuery.Field> fields) {
        SrvPoiInfo poi = row.info();
        SrvPoiMultiLang target = rows.get(lang);
        SrvPoiMultiLang fallback = rows.get(LanguageResolver.DEFAULT_LANG);
        List<PoiFeatureResponse.OperatingHour> hours = fields.contains(PracticalInfoQuery.Field.OPERATING_HOURS)
                ? StoredJsonParser.operatingHours(poi.getPoiId(), poi.getOperatingHours())
                : null;
        String holiday = fields.contains(PracticalInfoQuery.Field.HOLIDAY_EXCEPTIONS)
                ? StoredJsonParser.singleJsonValueOrNull(poi.getPoiId(), poi.getHolidayExceptions())
                : null;
        return new PoiPracticalInfoResponse(
                row.inputId(),
                poi.getPoiId(),
                poi.getPoiName(),
                firstNonBlank(text(target, SrvPoiMultiLang::getDescription), text(fallback, SrvPoiMultiLang::getDescription)),
                toLabel(StoredJsonParser.labelValue(poi.getPoiId(), "time_to_spend", text(target, SrvPoiMultiLang::getTimeToSpend)),
                        StoredJsonParser.labelValue(poi.getPoiId(), "time_to_spend", text(fallback, SrvPoiMultiLang::getTimeToSpend))),
                toLabel(StoredJsonParser.labelValue(poi.getPoiId(), "cost", text(target, SrvPoiMultiLang::getCost)),
                        StoredJsonParser.labelValue(poi.getPoiId(), "cost", text(fallback, SrvPoiMultiLang::getCost))),
                toLabel(StoredJsonParser.labelValue(poi.getPoiId(), "best_time", text(target, SrvPoiMultiLang::getBestTime)),
                        StoredJsonParser.labelValue(poi.getPoiId(), "best_time", text(fallback, SrvPoiMultiLang::getBestTime))),
                cover,
                new PoiPracticalInfoResponse.Ratings(
                        poi.getSourceName(),
                        poi.getRatingCount(),
                        poi.getRatingOverall() == null ? null : poi.getRatingOverall().doubleValue()),
                new PoiPracticalInfoResponse.BusinessTags(
                        poi.getBusinessSector(),
                        poi.getBusinessCategory(),
                        firstNonBlank(text(target, SrvPoiMultiLang::getBusinessSectorLabel), text(fallback, SrvPoiMultiLang::getBusinessSectorLabel)),
                        firstNonBlank(text(target, SrvPoiMultiLang::getBusinessCategoryLabel), text(fallback, SrvPoiMultiLang::getBusinessCategoryLabel))),
                new PoiPracticalInfoResponse.Status(poi.getOperatingStatus(), poi.getIsVerified(), poi.getIsRecommended(), poi.getIsBookable()),
                hours == null ? null : new PoiPracticalInfoResponse.OperatingHours(hours),
                holiday,
                addressOf(poi),
                geoOf(poi),
                poi.getPhone(),
                poi.getEmail(),
                poi.getWebsiteUrl(),
                destinationsOf(poi)
        );
    }

    @Transactional(readOnly = true)
    public List<PoiAmenityGroupResponse> getAmenities(String poiId, String targetLang) {
        String resolved = poiIdResolver.resolve(poiId);
        String lang = blankToDefault(targetLang);
        List<SrvPoiAmenity> amenities = amenityRepository.findByPoiIdAndDeletedAtIsNull(resolved);
        if (amenities.isEmpty()) {
            return Collections.emptyList();
        }
        Comparator<SrvPoiAmenity> langOrder = amenityLangOrder(lang);
        Map<String, List<SrvPoiAmenity>> byGroup = amenities.stream()
                .collect(Collectors.groupingBy(SrvPoiAmenity::getAmenityGroup));
        List<String> sortedGroups = byGroup.keySet().stream().sorted().toList();
        List<PoiAmenityGroupResponse> result = new ArrayList<>(sortedGroups.size());
        for (String groupCode : sortedGroups) {
            List<SrvPoiAmenity> groupRows = byGroup.get(groupCode);
            String groupLabel = groupRows.stream()
                    .sorted(langOrder.thenComparing(SrvPoiAmenity::getAmenity, Comparator.nullsLast(Comparator.naturalOrder())))
                    .map(SrvPoiAmenity::getAmenityGroupLabel)
                    .filter(PoiService::isNonBlank)
                    .findFirst()
                    .orElse(null);
            Map<String, List<SrvPoiAmenity>> byAmenity = groupRows.stream()
                    .collect(Collectors.groupingBy(SrvPoiAmenity::getAmenity));
            List<String> sortedAmenities = byAmenity.keySet().stream().sorted().toList();
            List<PoiAmenityGroupResponse.Item> items = new ArrayList<>(sortedAmenities.size());
            for (String amenityCode : sortedAmenities) {
                List<SrvPoiAmenity> orderedRows = byAmenity.get(amenityCode).stream()
                        .sorted(langOrder)
                        .toList();
                items.add(new PoiAmenityGroupResponse.Item(
                        amenityCode,
                        firstNonBlankFrom(orderedRows, SrvPoiAmenity::getAmenityLabel),
                        firstNonBlankFrom(orderedRows, SrvPoiAmenity::getCategoryGroup),
                        firstNonBlankFrom(orderedRows, SrvPoiAmenity::getCategoryGroupLabel)));
            }
            result.add(new PoiAmenityGroupResponse(groupCode, groupLabel, items));
        }
        return result;
    }

    List<String> normalizeSectors(List<String> raw) {
        if (raw == null || raw.isEmpty()) {
            return DEFAULT_SECTORS;
        }
        LinkedHashSet<String> seen = new LinkedHashSet<>();
        for (String value : raw) {
            if (value == null) {
                continue;
            }
            String cleaned = value.trim().toLowerCase();
            if (cleaned.isEmpty()) {
                continue;
            }
            if (!SECTOR.matcher(cleaned).matches()) {
                throw new IllegalArgumentException("business_sector_priority contains an invalid value");
            }
            seen.add(cleaned);
        }
        return seen.isEmpty() ? DEFAULT_SECTORS : List.copyOf(seen);
    }

    private Map<String, ResolvedCover> resolveCovers(List<SrvPoiInfo> pois) {
        Map<String, ResolvedCover> resolved = new HashMap<>();
        Set<String> missingIds = new LinkedHashSet<>();
        for (SrvPoiInfo poi : pois) {
            if (resolved.containsKey(poi.getPoiId())) {
                continue;
            }
            if (isNonBlank(poi.getCoverCdnUrl())) {
                resolved.put(poi.getPoiId(), new ResolvedCover(
                        poi.getCoverFileId(),
                        poi.getCoverId(),
                        poi.getCoverCdnUrl(),
                        poi.getCoverBlurHash(),
                        poi.getCoverWidthPx(),
                        poi.getCoverHeightPx(),
                        poi.getCoverMimeType()));
            } else {
                missingIds.add(poi.getPoiId());
            }
        }
        if (!missingIds.isEmpty()) {
            for (SrvPoiMediaGallery row : mediaGalleryRepository.findActiveCoversByPoiIdIn(List.copyOf(missingIds))) {
                if (isNonBlank(row.getCdnUrl())) {
                    resolved.putIfAbsent(row.getPoiId(), new ResolvedCover(
                            row.getFileId(),
                            row.getMediaId(),
                            row.getCdnUrl(),
                            row.getBlurHash(),
                            row.getWidthPx(),
                            row.getHeightPx(),
                            row.getMimeType()));
                }
            }
        }
        return resolved;
    }

    private CompactPoiResponse mapToCompactResponse(
            SrvPoiInfo poi, String targetLang, Map<String, SrvPoiMultiLang> multiLangs, ResolvedCover resolvedCover) {
        CompactPoiResponse.Cover cover = resolvedCover == null
                ? null
                : new CompactPoiResponse.Cover(
                        resolvedCover.id(),
                        resolvedCover.mediaId(),
                        resolvedCover.cdnUrl(),
                        resolvedCover.blurHash(),
                        resolvedCover.widthPx(),
                        resolvedCover.heightPx(),
                        resolvedCover.mimeType());
        CompactPoiResponse.Rating rating = null;
        if (poi.getRatingOverall() != null || poi.getRatingCount() != null) {
            rating = new CompactPoiResponse.Rating(
                    poi.getRatingOverall() == null ? null : poi.getRatingOverall().doubleValue(),
                    poi.getRatingCount());
        }
        CompactPoiResponse.BusinessTags businessTags = null;
        if (poi.getBusinessSector() != null || poi.getBusinessCategory() != null) {
            List<String> subcategories = SubcategoryTagsParser.parse(poi.getSubcategoryTags());
            businessTags = new CompactPoiResponse.BusinessTags(
                    poi.getBusinessSector(),
                    poi.getBusinessCategory(),
                    subcategories.isEmpty() ? null : subcategories,
                    langFieldOf(targetLang, multiLangs, SrvPoiMultiLang::getBusinessSectorLabel),
                    langFieldOf(targetLang, multiLangs, SrvPoiMultiLang::getBusinessCategoryLabel));
        }
        return new CompactPoiResponse(
                poi.getPoiId(),
                poi.getPoiName(),
                descriptionOf(targetLang, multiLangs),
                cover,
                rating,
                businessTags,
                addressOf(poi),
                geoOf(poi),
                destinationsOf(poi));
    }

    private PoiFeatureResponse mapFeature(
            SrvPoiInfo poi, String lang, Map<String, SrvPoiMultiLang> multiLangs, ResolvedCover resolvedCover) {
        List<PoiFeatureResponse.Rating> ratings = List.of();
        if (poi.getRatingOverall() != null || poi.getRatingCount() != null) {
            ratings = List.of(new PoiFeatureResponse.Rating(
                    poi.getSourceName(),
                    poi.getRatingCount(),
                    poi.getRatingOverall() == null ? null : poi.getRatingOverall().doubleValue()));
        }
        List<String> tags = SubcategoryTagsParser.parse(poi.getSubcategoryTags());
        PoiFeatureResponse.Cover cover = resolvedCover == null
                ? new PoiFeatureResponse.Cover(null, null, null, null, null, null, null)
                : new PoiFeatureResponse.Cover(
                        resolvedCover.id(),
                        resolvedCover.mediaId(),
                        resolvedCover.cdnUrl(),
                        resolvedCover.blurHash(),
                        resolvedCover.widthPx(),
                        resolvedCover.heightPx(),
                        resolvedCover.mimeType());
        return new PoiFeatureResponse(
                poi.getPoiId(),
                poi.getPoiName(),
                descriptionOf(lang, multiLangs),
                cover,
                ratings,
                new PoiFeatureResponse.BusinessTags(
                        poi.getBusinessSector(),
                        poi.getBusinessCategory(),
                        tags.isEmpty() ? null : tags,
                        langFieldOf(lang, multiLangs, SrvPoiMultiLang::getBusinessSectorLabel),
                        langFieldOf(lang, multiLangs, SrvPoiMultiLang::getBusinessCategoryLabel)),
                new PoiFeatureResponse.Status(poi.getOperatingStatus(), poi.getIsVerified(), poi.getIsRecommended(), poi.getIsBookable()),
                StoredJsonParser.operatingHours(poi.getPoiId(), poi.getOperatingHours()),
                addressOf(poi),
                geoOf(poi));
    }

    private PoiReviewItemResponse mapReview(SrvPoiReview review) {
        Double rating = review.getRating() != null ? review.getRating().doubleValue()
                : (review.getRatingOverall() != null ? review.getRatingOverall().doubleValue() : null);
        return new PoiReviewItemResponse(review.getReviewId(), review.getAuthorName(), rating, review.getReviewText(), review.getReviewDate(), review.getSourceName());
    }

    private Map<String, Map<String, SrvPoiMultiLang>> loadLangs(List<String> poiIds, String lang) {
        Set<String> langs = lang.equalsIgnoreCase(LanguageResolver.DEFAULT_LANG)
                ? Set.of(LanguageResolver.DEFAULT_LANG)
                : Set.of(lang, LanguageResolver.DEFAULT_LANG);
        return loadLangs(poiIds, langs);
    }

    private Map<String, Map<String, SrvPoiMultiLang>> loadLangs(List<String> poiIds, Set<String> langs) {
        Map<String, Map<String, SrvPoiMultiLang>> byPoi = new HashMap<>();
        for (SrvPoiMultiLang row : multiLangRepository.findByPoiIdInAndLangIn(poiIds, langs)) {
            byPoi.computeIfAbsent(row.getPoiId(), key -> new HashMap<>()).put(row.getLang(), row);
        }
        return byPoi;
    }

    private String descriptionOf(String lang, Map<String, SrvPoiMultiLang> multiLangs) {
        return langFieldOf(lang, multiLangs, SrvPoiMultiLang::getDescription);
    }

    private String langFieldOf(
            String lang,
            Map<String, SrvPoiMultiLang> multiLangs,
            java.util.function.Function<SrvPoiMultiLang, String> getter) {
        if (multiLangs == null) {
            return null;
        }
        return firstNonBlank(text(multiLangs.get(lang), getter),
                text(multiLangs.get(LanguageResolver.DEFAULT_LANG), getter));
    }

    private static Comparator<SrvPoiAmenity> amenityLangOrder(String requestedLang) {
        return Comparator.comparingInt((SrvPoiAmenity a) -> amenityLangRank(a.getLang(), requestedLang))
                .thenComparing(SrvPoiAmenity::getLang, Comparator.nullsLast(Comparator.naturalOrder()));
    }

    private static int amenityLangRank(String rowLang, String requestedLang) {
        if (rowLang == null) {
            return 3;
        }
        if (rowLang.equals(requestedLang)) {
            return 0;
        }
        if (LanguageResolver.DEFAULT_LANG.equals(rowLang)) {
            return 1;
        }
        if ("en".equals(rowLang)) {
            return 2;
        }
        return 3;
    }

    private static String firstNonBlankFrom(
            List<SrvPoiAmenity> rows, java.util.function.Function<SrvPoiAmenity, String> getter) {
        for (SrvPoiAmenity row : rows) {
            String value = getter.apply(row);
            if (isNonBlank(value)) {
                return value;
            }
        }
        return null;
    }

    private static boolean isNonBlank(String value) {
        if (value == null) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (!Character.isWhitespace(c) && c != '\u00A0' && c != '\u2007' && c != '\u202F') {
                return true;
            }
        }
        return false;
    }

    private CompactPoiResponse.Address addressOf(SrvPoiInfo poi) {
        if (poi.getFullAddress() == null && poi.getCity() == null && poi.getDistrict() == null) {
            return null;
        }
        return new CompactPoiResponse.Address(
                poi.getFullAddress(), poi.getStreet(), poi.getWard(), poi.getDistrict(), poi.getCity(), poi.getCountryCode());
    }

    private CompactPoiResponse.GeoLocation geoOf(SrvPoiInfo poi) {
        if (poi.getLat() == null || poi.getLng() == null) {
            return null;
        }
        return new CompactPoiResponse.GeoLocation(poi.getLat(), poi.getLng());
    }

    private static PoiPracticalInfoResponse.LabelValue toLabel(StoredJsonParser.LabelValue target, StoredJsonParser.LabelValue fallback) {
        StoredJsonParser.LabelValue chosen = target != null ? target : fallback;
        if (chosen == null) {
            return null;
        }
        return new PoiPracticalInfoResponse.LabelValue(chosen.label(), chosen.value());
    }

    private static String text(SrvPoiMultiLang row, java.util.function.Function<SrvPoiMultiLang, String> getter) {
        return row == null ? null : getter.apply(row);
    }

    private static String firstNonBlank(String target, String fallback) {
        if (target != null && !target.isBlank()) {
            return target;
        }
        if (fallback != null && !fallback.isBlank()) {
            return fallback;
        }
        return null;
    }

    private static String blankToDefault(String lang) {
        return lang != null && !lang.isBlank() ? lang : LanguageResolver.DEFAULT_LANG;
    }

    private static CompactPoiResponse.Destinations destinationsOf(SrvPoiInfo poi) {
        return new CompactPoiResponse.Destinations(
                destinationArray(poi.getPoiId(), "destination_id", poi.getDestinationId()),
                destinationArray(poi.getPoiId(), "destination_name", poi.getDestinationName()));
    }

    /** Mảng chuỗi JSON nguyên thứ tự. Null, rỗng, không phải mảng, hoặc phần tử không phải chuỗi thì null. */
    static List<String> destinationArray(String poiId, String field, String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        JsonNode node;
        try {
            node = DESTINATION_JSON.readTree(raw);
        } catch (JsonProcessingException ex) {
            warnDestination(poiId, field, "INVALID_JSON");
            return null;
        }
        if (node == null || node.isNull() || node.isMissingNode()) {
            return null;
        }
        if (!node.isArray()) {
            warnDestination(poiId, field, "NOT_ARRAY");
            return null;
        }
        List<String> out = new ArrayList<>(node.size());
        for (JsonNode element : node) {
            if (!element.isTextual()) {
                warnDestination(poiId, field, "BAD_ELEMENT");
                return null;
            }
            out.add(element.textValue());
        }
        return Collections.unmodifiableList(out);
    }

    private static void warnDestination(String poiId, String field, String reason) {
        log.warn("stored_json_parse_failed poi_id={} field={} reason={}", poiId, field, reason);
    }
}
