FABRIC_NOTEBOOK_NAME = 'NB_00_ORCHES_SLV_TO_GLD'
FABRIC_NOTEBOOK_KIND = 'orchestrator'
FABRIC_RUN_LIBRARY = 'NB_LIB_TRANSFORM_SLV_GLD'

# %% parameters id=3485be21
p_pl_name = "PL_VV_TRANSFORM_SLV_TO_GLD_1H"
p_run_id = ""
p_mode = "RUN"
p_max_parallel = "3"
p_node_timeout_min = "20"
p_dag_timeout_min = "45"
p_lock_timeout_min = "90"
p_force_nodes = ""
p_history_limit = "1000"
p_non_data_ops = ""
p_in_process = "true"

# %% cell id=f82efe02
RUN_SUMMARY = orchestrate(
    p_pl_name=p_pl_name, p_run_id=p_run_id, p_mode=p_mode, p_max_parallel=p_max_parallel,
    p_node_timeout_min=p_node_timeout_min, p_dag_timeout_min=p_dag_timeout_min, p_lock_timeout_min=p_lock_timeout_min,
    p_force_nodes=p_force_nodes, p_history_limit=p_history_limit, p_non_data_ops=p_non_data_ops,
    p_in_process=p_in_process)
print(json_dumps(RUN_SUMMARY))
