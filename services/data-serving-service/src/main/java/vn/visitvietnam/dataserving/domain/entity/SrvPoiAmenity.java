package vn.visitvietnam.dataserving.domain.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.time.LocalDateTime;

/**
 * JPA Entity mapping POI Sector Amenity table {@code srv_poi_amenity}.
 * Primary key: {@code (poi_id, amenity_group, amenity, lang)}.
 */
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
@Entity
@Table(name = "srv_poi_amenity", schema = "apps")
@IdClass(PoiAmenityId.class)
public class SrvPoiAmenity {

    @Id
    @Column(name = "poi_id", nullable = false)
    private String poiId;

    @Column(name = "business_sector")
    private String businessSector;

    @Column(name = "category_group")
    private String categoryGroup;

    @Id
    @Column(name = "amenity_group", nullable = false)
    private String amenityGroup;

    @Id
    @Column(name = "amenity", nullable = false)
    private String amenity;

    @Id
    @Column(name = "lang", nullable = false)
    private String lang;

    @Column(name = "category_group_label")
    private String categoryGroupLabel;

    @Column(name = "amenity_group_label")
    private String amenityGroupLabel;

    @Column(name = "amenity_label")
    private String amenityLabel;

    @Column(name = "row_hash")
    private String rowHash;

    @Column(name = "created_at")
    private LocalDateTime createdAt;

    @Column(name = "updated_at")
    private LocalDateTime updatedAt;

    @Column(name = "deleted_at")
    private LocalDateTime deletedAt;

    @Column(name = "ingestion_ts")
    private LocalDateTime ingestionTs;
}

