package vn.visitvietnam.dataserving.api.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import io.swagger.v3.oas.annotations.media.Schema;

@JsonInclude(JsonInclude.Include.ALWAYS)
@Schema(description = "Mục media gallery trong thư viện ảnh của POI")
public record PoiGalleryItemResponse(
        @JsonProperty("id")
        @Schema(description = "apps.srv_poi_media_gallery.file_id", example = "650745105623310604")
        String id,

        @JsonProperty("media_id")
        @Schema(description = "apps.srv_poi_media_gallery.media_id", example = "med_01jk9a7b")
        String mediaId,

        @JsonProperty("cdn_url")
        @Schema(description = "apps.srv_poi_media_gallery.cdn_url", example = "https://cdn.example.com/pois/mau/1.jpg")
        String cdnUrl,

        @JsonProperty("blur_hash")
        @Schema(description = "apps.srv_poi_media_gallery.blur_hash", example = "LEHV6nWB2yk8pyo0adR*.7kCMdnj")
        String blurHash,

        @JsonProperty("width_px")
        @Schema(description = "apps.srv_poi_media_gallery.width_px", example = "1200")
        Integer widthPx,

        @JsonProperty("height_px")
        @Schema(description = "apps.srv_poi_media_gallery.height_px", example = "800")
        Integer heightPx,

        @JsonProperty("mime_type")
        @Schema(description = "apps.srv_poi_media_gallery.mime_type", example = "image/jpeg")
        String mimeType,

        @JsonProperty("display_order")
        @Schema(description = "apps.srv_poi_media_gallery.display_order", example = "1")
        Integer displayOrder
) {}
