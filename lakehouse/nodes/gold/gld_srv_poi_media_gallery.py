from __future__ import annotations

from typing import Any

NODE_NOTEBOOK_NAME = "NB_GLD_SRV_POI_MEDIA_GALLERY"
NODE_LIBRARY = "NB_LIB_TRANSFORM_SLV_GLD"
NODE_TITLE = "RECOMPUTE `lh_vv_gold.dbo.gld_srv_poi_media_gallery` from `slv_poi_media_info`."

OUT_COLS = (
    "media_id",
    "poi_id",
    "source_name",
    "photo_api_uri",
    "display_order",
    "width_px",
    "height_px",
    "photographer",
    "blob_url",
    "thumbnail_url",
    "is_cover",
    "is_active",
)
# ADR-0004
HAS_NON_BLANK_BLOB_URL = "coalesce(trim(blob_url), '') <> ''"
ELIGIBLE_COVER_ROW = f"coalesce(is_active, true) AND {HAS_NON_BLANK_BLOB_URL}"
COVER_WINDOW_SQL = (
    f"{ELIGIBLE_COVER_ROW} AND row_number() OVER (PARTITION BY poi_id ORDER BY "
    f"CASE WHEN {ELIGIBLE_COVER_ROW} THEN 0 ELSE 1 END, is_cover DESC NULLS LAST, "
    "display_order ASC NULLS LAST, media_id ASC) = 1"
)


def require_columns(df: Any, cols: tuple[str, ...], source_name: str, error_cls: type[Exception]) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise error_cls(f"gld_srv_poi_media_gallery: {source_name} missing {missing}")


def build_node(ctx: Any, *, f_mod: Any, config_error_cls: type[Exception]) -> Any:
    media = ctx.input("media")
    require_columns(media, OUT_COLS, "slv_poi_media_info", config_error_cls)
    return media.select(
        *[f_mod.expr(COVER_WINDOW_SQL).alias(c) if c == "is_cover" else f_mod.col(c) for c in OUT_COLS]
    )


def build_spec(node_spec_cls: Any, *, f_mod: Any, config_error_cls: type[Exception]) -> Any:
    return node_spec_cls(
        trg_tbl="gld_srv_poi_media_gallery",
        inputs={"media": "slv_poi_media_info"},
        pk=("media_id", "poi_id"),
        build=lambda ctx: build_node(ctx, f_mod=f_mod, config_error_cls=config_error_cls),
        required_inputs=("media",),
        unique_checks=(("one_cover_per_poi", ("poi_id",), "is_cover"),),
        block_checks=(
            ("cover_without_image", "is_cover AND coalesce(trim(blob_url), '') = ''"),
            ("cover_inactive", "is_cover AND NOT coalesce(is_active, true)"),
            ("is_cover_null", "is_cover IS NULL"),
        ),
        warn_checks=(("cover_no_display_order", "is_cover AND display_order IS NULL"),),
        soft_delete_set={"is_active": "false"},
        write_mode="MERGE",
    )
