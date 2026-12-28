package vn.visitvietnam.dataserving.api.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonRawValue;
import io.swagger.v3.oas.annotations.media.Schema;

import java.util.List;

@JsonInclude(JsonInclude.Include.ALWAYS)
@Schema(description = "Thông tin thực tế của một POI")
public record PoiPracticalInfoResponse(
        String id,
        @JsonProperty("poi_id") String poiId,
        String name,
        String description,
        @JsonProperty("time_to_spend") LabelValue timeToSpend,
        LabelValue cost,
        @JsonProperty("best_time") LabelValue bestTime,
        Cover cover,
        Ratings ratings,
        @JsonProperty("business_tags") BusinessTags businessTags,
        Status status,
        Booking booking,
        @JsonProperty("operating_hours") OperatingHours operatingHours,
        @JsonRawValue
        @JsonProperty("holiday_exceptions")
        @Schema(
                types = {"array", "null"},
                description = "Mảng JSON nguyên từ apps.srv_poi_info.holiday_exceptions. JSON hỏng thì null. Không đổi khóa bên trong."
        )
        String holidayExceptions,
        CompactPoiResponse.Address address,
        @JsonProperty("geo_location") CompactPoiResponse.GeoLocation geoLocation,
        String phone,
        String email,
        @JsonProperty("website_url") String websiteUrl,
        CompactPoiResponse.Destinations destinations
) {
    public record LabelValue(String label, String value) {}

    @JsonInclude(JsonInclude.Include.ALWAYS)
    public record Cover(
            @JsonProperty("id")
            @Schema(description = "apps.srv_poi_info.cover_file_id khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.file_id")
            String id,
            @JsonProperty("media_id")
            @Schema(description = "apps.srv_poi_info.cover_id khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.media_id")
            String mediaId,
            @JsonProperty("cdn_url")
            @Schema(description = "apps.srv_poi_info.cover_cdn_url khi khác rỗng, ngược lại apps.srv_poi_media_gallery.cdn_url")
            String cdnUrl,
            @JsonProperty("blur_hash")
            @Schema(description = "apps.srv_poi_info.cover_blur_hash khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.blur_hash")
            String blurHash,
            @JsonProperty("width_px")
            @Schema(description = "apps.srv_poi_info.cover_width_px khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.width_px")
            Integer widthPx,
            @JsonProperty("height_px")
            @Schema(description = "apps.srv_poi_info.cover_height_px khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.height_px")
            Integer heightPx,
            @JsonProperty("mime_type")
            @Schema(description = "apps.srv_poi_info.cover_mime_type khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.mime_type")
            String mimeType
    ) {}

    public record Ratings(
            String source,
            @JsonProperty("ratings_count") Integer ratingsCount,
            @JsonProperty("ratings_avg_score") Double ratingsAvgScore
    ) {}

    public record BusinessTags(
            @JsonProperty("business_sector") String businessSector,
            @JsonProperty("business_category") String businessCategory,
            @JsonProperty("business_sector_label") String businessSectorLabel,
            @JsonProperty("business_category_label") String businessCategoryLabel
    ) {}

    public record Status(
            @JsonProperty("operating_status") String operatingStatus,
            @JsonProperty("is_verified") Boolean isVerified,
            @JsonProperty("is_recommended") Boolean isRecommended,
            @JsonProperty("is_bookable") Boolean isBookable
    ) {}

    @JsonInclude(JsonInclude.Include.ALWAYS)
    public record Booking(
            @JsonProperty("booking_status")
            @Schema(description = "Trạng thái đặt chỗ passthrough nguyên văn từ apps.srv_poi_info.booking_status.")
            String bookingStatus,
            @JsonProperty("booking_method")
            @Schema(description = "Phương thức đặt chỗ passthrough nguyên văn từ apps.srv_poi_info.booking_method.")
            String bookingMethod,
            @JsonProperty("booking_url")
            @Schema(description = "URL đặt chỗ passthrough nguyên văn (chưa kiểm duyệt scheme) từ apps.srv_poi_info.booking_url; client/UI bắt buộc kiểm tra scheme http/https trước khi render hoặc điều hướng.")
            String bookingUrl
    ) {}

    public record OperatingHours(List<PoiFeatureResponse.OperatingHour> value) {}
}
