# ADR-0004
FABRIC_NOTEBOOK_NAME = 'NB_GLD_SRV_POI_MEDIA_GALLERY'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=srvgalleryparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=srvgallerybuild
OUT_COLS = ("media_id", "poi_id", "source_name", "photo_api_uri", "display_order", "width_px", "height_px",
            "photographer", "blob_url", "thumbnail_url", "is_cover", "is_active")
HAS_IMAGE = "coalesce(trim(blob_url), '') <> ''"
ELIGIBLE = f"coalesce(is_active, true) AND {HAS_IMAGE}"
COVER_SQL = (f"{ELIGIBLE} AND row_number() OVER (PARTITION BY poi_id ORDER BY "
             f"CASE WHEN {ELIGIBLE} THEN 0 ELSE 1 END, is_cover DESC NULLS LAST, "
             "display_order ASC NULLS LAST, media_id ASC) = 1")

def _require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_media_gallery: {name} thiếu {missing}")

def build(ctx):
    media = ctx.input("media")
    _require(media, OUT_COLS, "slv_poi_media_info")
    return media.select(*[F.expr(COVER_SQL).alias(c) if c == "is_cover" else F.col(c) for c in OUT_COLS])

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_media_gallery",
    inputs={"media": "slv_poi_media_info"},
    pk=("media_id", "poi_id"),
    build=build,
    required_inputs=("media",),
    unique_checks=(("one_cover_per_poi", ("poi_id",), "is_cover"),),
    block_checks=(("cover_without_image", "is_cover AND coalesce(trim(blob_url), '') = ''"),
                  ("cover_inactive", "is_cover AND NOT coalesce(is_active, true)"),
                  ("is_cover_null", "is_cover IS NULL")),
    warn_checks=(("cover_no_display_order", "is_cover AND display_order IS NULL"),),
    soft_delete_set={"is_active": "false"},
    write_mode="MERGE",
)

# %% cell id=srvgalleryres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvgalleryexit
notebookutils.notebook.exit(finish_node(RES))
