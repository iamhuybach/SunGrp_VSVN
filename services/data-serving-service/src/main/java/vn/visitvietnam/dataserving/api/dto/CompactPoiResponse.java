package vn.visitvietnam.dataserving.api.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.ArraySchema;
import io.swagger.v3.oas.annotations.media.Schema;

import java.util.List;

/**
 * DTO dữ liệu rút gọn của POI phục vụ danh sách / feed theo đúng chuẩn Confluence spec (API 1).
 * Giữ nguyên đầy đủ schema contract các trường và hiển thị giá trị null khi không có dữ liệu.
 */
@JsonInclude(JsonInclude.Include.ALWAYS)
@Schema(description = "Thông tin tóm tắt rút gọn của POI phục vụ danh sách / feed")
public record CompactPoiResponse(
        @Schema(description = "Mã định danh duy nhất của POI", example = "poi_01jk9a7b8c")
        String id,

        @Schema(description = "Tên địa điểm", example = "Nhà hát Lớn Hà Nội")
        String name,

        @Schema(description = "Mô tả tóm tắt địa điểm", example = "Công trình kiến trúc lịch sử nổi bật tại trung tâm thủ đô.")
        String description,

        @Schema(description = "Ảnh đại diện")
        Cover cover,

        @Schema(description = "Điểm xếp hạng tổng thể")
        Rating rating,

        @JsonProperty("business_tags")
        @Schema(description = "Thông tin phân loại ngành nghề")
        BusinessTags businessTags,

        @Schema(description = "Địa chỉ hành chính")
        Address address,

        @JsonProperty("geo_location")
        @Schema(description = "Tọa độ địa lý")
        GeoLocation geoLocation,

        @Schema(description = "Điểm đến")
        Destinations destinations
) {

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Ảnh đại diện (Cover) của POI")
    public record Cover(
            @JsonProperty("id")
            @Schema(description = "apps.srv_poi_info.cover_file_id khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.file_id", example = "650745105623310604")
            String id,

            @JsonProperty("media_id")
            @Schema(description = "apps.srv_poi_info.cover_id khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.media_id", example = "med_01jk9a7b")
            String mediaId,

            @JsonProperty("cdn_url")
            @Schema(description = "apps.srv_poi_info.cover_cdn_url khi khác rỗng, ngược lại apps.srv_poi_media_gallery.cdn_url", example = "https://cdn.example.com/pois/mau/cover.jpg")
            String cdnUrl,

            @JsonProperty("blur_hash")
            @Schema(description = "apps.srv_poi_info.cover_blur_hash khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.blur_hash", example = "LEHV6nWB2yk8pyo0adR*.7kCMdnj")
            String blurHash,

            @JsonProperty("width_px")
            @Schema(description = "apps.srv_poi_info.cover_width_px khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.width_px", example = "1200")
            Integer widthPx,

            @JsonProperty("height_px")
            @Schema(description = "apps.srv_poi_info.cover_height_px khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.height_px", example = "800")
            Integer heightPx,

            @JsonProperty("mime_type")
            @Schema(description = "apps.srv_poi_info.cover_mime_type khi cover_cdn_url khác rỗng, ngược lại apps.srv_poi_media_gallery.mime_type", example = "image/jpeg")
            String mimeType
    ) {}

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Điểm đến")
    public record Destinations(
            @ArraySchema(
                    arraySchema = @Schema(types = {"array", "null"},
                            description = "apps.srv_poi_info.destination_id, mảng JSON chuỗi. Không phải mảng chuỗi JSON thì null."),
                    schema = @Schema(type = "string"))
            List<String> id,
            @JsonProperty("portal_id")
            @ArraySchema(
                    arraySchema = @Schema(types = {"array", "null"},
                            description = "apps.srv_poi_info.destination_portal_id, mảng JSON chuỗi. Không phải mảng chuỗi JSON thì null."),
                    schema = @Schema(type = "string"))
            List<String> portalId,
            @ArraySchema(
                    arraySchema = @Schema(types = {"array", "null"},
                            description = "apps.srv_poi_info.destination_name, mảng JSON chuỗi. Không phải mảng chuỗi JSON thì null."),
                    schema = @Schema(type = "string"))
            List<String> name
    ) {}

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Tổng hợp xếp hạng đánh giá của POI")
    public record Rating(
            @JsonProperty("ratings_avg_score")
            @Schema(description = "Điểm đánh giá trung bình", example = "4.8")
            Double ratingsAvgScore,

            @JsonProperty("ratings_count")
            @Schema(description = "Tổng số lượt đánh giá", example = "1250")
            Integer ratingsCount
    ) {
        public Double overall() { return ratingsAvgScore; }
        public Integer ratingCount() { return ratingsCount; }
    }

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Thẻ ngành nghề kinh doanh và phân loại POI")
    public record BusinessTags(
            @JsonProperty("business_sector")
            @Schema(description = "Mã ngành chính / sector", example = "tour_n_activities")
            String businessSector,

            @JsonProperty("business_category")
            @Schema(description = "Mã phân loại chi tiết", example = "attraction")
            String businessCategory,

            @JsonProperty("business_sector_label")
            @Schema(description = "Nhãn ngành chính theo ngôn ngữ yêu cầu từ apps.srv_poi_multi_lang.business_sector_label", example = "Tham quan & hoạt động")
            String businessSectorLabel,

            @JsonProperty("business_category_label")
            @Schema(description = "Nhãn phân loại chi tiết theo ngôn ngữ yêu cầu từ apps.srv_poi_multi_lang.business_category_label", example = "Điểm tham quan")
            String businessCategoryLabel
    ) {
        public String primaryCategory() { return businessCategory != null ? businessCategory : businessSector; }
    }

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Thông tin địa chỉ chi tiết của POI")
    public record Address(
            @JsonProperty("full_address")
            @Schema(description = "Địa chỉ đầy đủ", example = "Tràng Tiền, Quận Hoàn Kiếm, Hà Nội")
            String fullAddress,

            @Schema(description = "Tên đường phố", example = "Tràng Tiền")
            String street,

            @Schema(description = "Phường / Xã", example = "Phường Tràng Tiền")
            String ward,

            @Schema(description = "Quận / Huyện", example = "Quận Hoàn Kiếm")
            String district,

            @Schema(description = "Tỉnh / Thành phố", example = "Hà Nội")
            String city,

            @JsonProperty("country_code")
            @Schema(description = "Mã quốc gia ISO", example = "VN")
            String countryCode
    ) {}

    @JsonInclude(JsonInclude.Include.ALWAYS)
    @Schema(description = "Tọa độ địa lý WGS-84")
    public record GeoLocation(
            @Schema(description = "Vĩ độ (Latitude)", example = "21.028511")
            Double latitude,

            @Schema(description = "Kinh độ (Longitude)", example = "105.854444")
            Double longitude
    ) {
        public Double lat() { return latitude; }
        public Double lng() { return longitude; }
    }
}
