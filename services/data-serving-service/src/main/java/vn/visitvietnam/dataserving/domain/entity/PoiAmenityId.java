package vn.visitvietnam.dataserving.domain.entity;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

/**
 * Composite Primary Key for {@link SrvPoiAmenity}.
 * Maps compound key (poi_id, amenity_group, amenity, lang).
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class PoiAmenityId implements Serializable {

    private String poiId;
    private String amenityGroup;
    private String amenity;
    private String lang;
}

