from __future__ import annotations

from typing import Any

NODE_NOTEBOOK_NAME = "NB_GLD_SRV_POI_REVIEW"
NODE_LIBRARY = "NB_LIB_TRANSFORM_SLV_GLD"
NODE_TITLE = "RECOMPUTE `lh_vv_gold.dbo.gld_srv_poi_review` from `slv_3p_poi_review`, `slv_3p_poi_rating`, and `slv_3p_poi`."

REVIEW_COLS = ("review_id", "poi_id", "rating", "text", "time", "author_name")
RATING_COLS = ("poi_id", "rating_overall", "rating_count")
SOURCE_TYPES = {
    "slv_3p_poi_review": {"rating": "decimal(4,2)"},
    "slv_3p_poi_rating": {"rating_overall": "decimal(4,2)", "rating_count": "bigint"},
}
GOOGLE_SOURCE_NAME = "google"
OUT_COLS = (
    "review_id",
    "poi_id",
    "rating_overall",
    "rating_count",
    "title",
    "review_text",
    "rating",
    "review_date",
    "author_name",
    "source_name",
)


def require_columns(df: Any, cols: tuple[str, ...], source_name: str, error_cls: type[Exception]) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise error_cls(f"gld_srv_poi_review: {source_name} missing {missing}")


def require_types(df: Any, source_name: str, error_cls: type[Exception]) -> None:
    got = dict(df.dtypes)
    bad = {c: got[c] for c, expected in SOURCE_TYPES[source_name].items() if got[c] != expected}
    if bad:
        raise error_cls(f"gld_srv_poi_review: {source_name} type mismatch {bad}, expected {SOURCE_TYPES[source_name]}")


def filter_existing_parent_pois(df: Any, poi: Any, ctx: Any, *, f_mod: Any) -> Any:
    keys = poi.select("poi_id").where(f_mod.col("poi_id").isNotNull()).distinct()
    dropped = df.join(keys, "poi_id", "left_anti").agg(f_mod.countDistinct("poi_id").alias("n")).first()["n"]
    ctx.warn("orphan_poi_dropped", dropped)
    return df.join(keys, "poi_id", "left_semi")


def build_node(
    ctx: Any,
    *,
    f_mod: Any,
    config_error_cls: type[Exception],
    qg_error_cls: type[Exception],
) -> Any:
    rv = ctx.input("review")
    rt = ctx.input("rating")
    poi = ctx.input("poi")
    require_columns(rv, REVIEW_COLS, "slv_3p_poi_review", config_error_cls)
    require_columns(rt, RATING_COLS, "slv_3p_poi_rating", config_error_cls)
    require_columns(poi, ("poi_id",), "slv_3p_poi", config_error_cls)
    require_types(rv, "slv_3p_poi_review", config_error_cls)
    require_types(rt, "slv_3p_poi_rating", config_error_cls)
    rv = filter_existing_parent_pois(rv, poi, ctx, f_mod=f_mod)
    rt = rt.select(*RATING_COLS)
    dup = rt.where(f_mod.col("poi_id").isNotNull()).groupBy("poi_id").count().where("count > 1").count()
    if dup:
        raise qg_error_cls(f"gld_srv_poi_review: slv_3p_poi_rating has {dup} duplicate poi_id rows")
    review = rv.select(
        "review_id",
        "poi_id",
        "rating",
        f_mod.col("text").alias("review_text"),
        f_mod.col("time").alias("review_date"),
        "author_name",
        f_mod.lit(GOOGLE_SOURCE_NAME).alias("source_name"),
        f_mod.lit(None).cast("string").alias("title"),
    )
    rows = review.join(rt.withColumn("_rated", f_mod.lit(True)), "poi_id", "left")
    ctx.metrics.update(rating_matched=rows.where("_rated IS NOT NULL").count())
    return rows.select(*OUT_COLS)


def build_spec(
    node_spec_cls: Any,
    *,
    f_mod: Any,
    config_error_cls: type[Exception],
    qg_error_cls: type[Exception],
) -> Any:
    return node_spec_cls(
        trg_tbl="gld_srv_poi_review",
        inputs={"review": "slv_3p_poi_review", "rating": "slv_3p_poi_rating", "poi": "slv_3p_poi"},
        pk=("review_id",),
        build=lambda ctx: build_node(
            ctx,
            f_mod=f_mod,
            config_error_cls=config_error_cls,
            qg_error_cls=qg_error_cls,
        ),
        required_inputs=("review", "poi"),
        write_mode="MERGE",
    )
