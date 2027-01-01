# ADR-0004, ADR-0010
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
OUT_COLS = ("media_id", "poi_id", "source_name", "photo_api_uri", "display_order",
            "photographer", "blob_url", "thumbnail_url", "is_cover", "is_active")

def _require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ConfigError(f"gld_srv_poi_media_gallery: {name} thiếu {missing}")

def _insert_active_default(del_ts):
    return F.when(del_ts.isNotNull(), F.lit(False)).otherwise(F.lit(True))

def arbitrate_gallery_cover(df, ctx):
    # ADR-0004, ADR-0010
    cur = ctx.current_target()
    if cur is not None and OWNER_COL in cur.columns:
        out_covers = (
            cur.where(
                F.col(OWNER_COL).isNotNull()
                & F.col("deleted_at").isNull()
                & F.coalesce(F.col("is_cover"), F.lit(False))
            )
            .select("media_id", "poi_id")
            .join(df.select("media_id", "poi_id").distinct(), ["media_id", "poi_id"], "left_anti")
            .select("poi_id")
            .distinct()
            .withColumn("_ov_has_out_cover", F.lit(True))
        )
        df = df.join(F.broadcast(out_covers), "poi_id", "left")
        has_outside_cover = F.coalesce(F.col("_ov_has_out_cover"), F.lit(False))
    else:
        has_outside_cover = F.lit(False)

    meta = F.col("__ov_m_is_cover")
    locked = meta.isNotNull()
    is_null_flag = F.coalesce(meta.getField("is_null"), F.lit(False))
    val_low = F.lower(F.trim(meta.getField("val")))
    locked_null = locked & (is_null_flag | meta.getField("val").isNull())
    locked_true = locked & (~is_null_flag) & F.coalesce(val_low == "true", F.lit(False))
    locked_false = locked & (locked_null | F.coalesce(val_low == "false", F.lit(False)))
    has_image = F.coalesce(F.trim(F.col("blob_url")), F.lit("")) != ""
    eligible = F.col(OVERRIDE_DELETED_AT_COL).isNull() & F.coalesce(F.col("is_active"), F.lit(True)) & has_image
    keep_owner = F.coalesce(F.col(OVERRIDE_KEEP_OWNER_COL), F.lit(False))
    blocked_outside = keep_owner & has_outside_cover & (~locked_true)
    can_be_cover = eligible & (~locked_false) & (~blocked_outside)

    cover_w = Window.partitionBy("poi_id").orderBy(
        F.when(eligible & locked_true, F.lit(0)).when(can_be_cover, F.lit(1)).otherwise(F.lit(2)),
        meta.getField("ots").desc_nulls_last(),
        meta.getField("ons").desc_nulls_last(),
        meta.getField("its").desc_nulls_last(),
        meta.getField("eid").desc_nulls_last(),
        F.col("is_cover").desc_nulls_last(),
        F.col("display_order").asc_nulls_last(),
        F.col("media_id").asc(),
    )
    ranked = (
        df.withColumn("_ov_el_lt", eligible & locked_true)
        .withColumn("_ov_in_lt", (~eligible) & locked_true)
        .withColumn("_ov_null_lt", locked_null)
        .withColumn("_ov_out_guarded", eligible & (~locked_false) & blocked_outside)
        .withColumn("_ov_out_coexist", has_outside_cover & locked_true)
        .withColumn("_ov_rn", F.row_number().over(cover_w))
        .withColumn("is_cover", F.coalesce(can_be_cover & (F.col("_ov_rn") == 1), F.lit(False)))
        .persist(StorageLevel.MEMORY_AND_DISK)
    )
    ctx.cached.append(ranked)
    warns = ranked.agg(
        F.sum(F.when(F.col("_ov_in_lt"), 1).otherwise(0)).alias("ineligible"),
        F.sum(F.when(F.col("_ov_el_lt") & (~F.col("is_cover")), 1).otherwise(0)).alias("multi_locked"),
        F.sum(F.when(F.col("_ov_null_lt"), 1).otherwise(0)).alias("null_locked"),
        F.sum(F.when(F.col("_ov_out_guarded") | (F.col("is_cover") & F.col("_ov_out_coexist")), 1).otherwise(0)).alias("outside_frame"),
    ).first()
    ctx.warn("override_cover_ineligible", warns["ineligible"])
    ctx.warn("override_cover_multi_locked", warns["multi_locked"])
    ctx.warn("override_cover_null_locked", warns["null_locked"])
    ctx.warn("override_cover_outside_frame", warns["outside_frame"])
    return ranked.select(*OUT_COLS, OVERRIDE_DELETED_AT_COL, OVERRIDE_KEEP_OWNER_COL)

def build(ctx):
    media = ctx.input("media")
    _require(media, OUT_COLS, "slv_poi_media_info")
    base = media.select(*OUT_COLS)
    overlaid = apply_field_overrides(
        base,
        ctx.input("overrides"),
        "srv_poi_media_gallery",
        ("media_id", "poi_id"),
        OUT_COLS,
        ctx,
        allow_insert=True,
        insert_defaults={
            "source_name": "management",
            "is_active": _insert_active_default,
            "is_cover": False,
        },
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
        return_field_meta=("is_cover",),
    ).persist(StorageLevel.MEMORY_AND_DISK)
    ctx.cached.append(overlaid)
    return arbitrate_gallery_cover(overlaid, ctx)

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_media_gallery",
    inputs={"media": "slv_poi_media_info", "overrides": "slv_poi_change_field_override"},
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
    reads_self=True,
    deleted_at_col="_ov_deleted_at",
    keep_owner_col="_ov_keep_owner",
)

# %% cell id=srvgalleryres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvgalleryexit
notebookutils.notebook.exit(finish_node(RES))
