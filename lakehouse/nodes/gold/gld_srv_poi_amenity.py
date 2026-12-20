# ADR-0003, ADR-0010
FABRIC_NOTEBOOK_NAME = 'NB_GLD_SRV_POI_AMENITY'
FABRIC_NOTEBOOK_KIND = 'node'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=srvamenityparam
p_exec_id = ""
p_run_id = ""
p_pl_name = ""
p_trg_fq = ""
p_pinned_json = ""
p_mode = "RUN"
p_force = "false"
p_history_limit = "1000"

# %% cell id=srvamenitybuild
OUT_COLS = ("poi_id", "business_sector", "category_group", "amenity_group", "amenity", "lang",
            "category_group_label", "amenity_group_label", "amenity_label")
OLD_SCHEMA_COL = "enum_group_code"

def build(ctx):
    if table_exists(ctx.trg_fq) and OLD_SCHEMA_COL in table_columns(ctx.trg_fq):
        raise ConfigError(f"{ctx.trg_fq} còn cột {OLD_SCHEMA_COL} (schema cũ): chạy d13py của NB_CREATE_DDL")
    base = ctx.input("amenity").select(
        "poi_id", "business_sector",
        F.col("category_group_code").alias("category_group"),
        F.col("enum_group_code").alias("amenity_group"),
        F.col("enum_code").alias("amenity"),
        "lang",
        F.col("category_group").alias("category_group_label"),
        F.col("amenity_group").alias("amenity_group_label"),
        F.col("enum_label").alias("amenity_label"),
    ).select(*OUT_COLS)
    return apply_field_overrides(
        base,
        ctx.input("overrides"),
        "srv_poi_amenity",
        ("poi_id", "amenity_group", "amenity", "lang"),
        OUT_COLS,
        ctx,
        allow_insert=False,
        deleted_at_col=OVERRIDE_DELETED_AT_COL,
        keep_owner_col=OVERRIDE_KEEP_OWNER_COL,
    )

SPEC = NodeSpec(
    trg_tbl="gld_srv_poi_amenity",
    inputs={"amenity": "slv_poi_amenity", "overrides": "slv_poi_change_field_override"},
    pk=("poi_id", "amenity_group", "amenity", "lang"),
    build=build,
    required_inputs=("amenity",),
    write_mode="MERGE",
    reads_self=True,
    deleted_at_col="_ov_deleted_at",
    keep_owner_col="_ov_keep_owner",
)

# %% cell id=srvamenityres
RES = run_node(SPEC, p_exec_id, p_run_id, p_pinned_json, p_mode, p_force, p_pl_name, p_trg_fq, p_history_limit)

# %% cell id=srvamenityexit
notebookutils.notebook.exit(finish_node(RES))
