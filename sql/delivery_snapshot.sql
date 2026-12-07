-- Substitute {database} and {curated_bucket} from docs/lake-scope-contract.yaml.
-- Execute CREATE and SELECT separately in the configured Athena workgroup.
CREATE EXTERNAL TABLE IF NOT EXISTS `{database}`.`delivery_history_snapshot` (
  schema_version int,
  repository string,
  cutover_at string,
  kind string,
  basis string,
  anchor string,
  title string,
  work_type string,
  first_observed_at string,
  commit_sha string,
  commit_type string,
  tag string,
  published_at string,
  evidence array<string>
)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://{curated_bucket}/delivery-history/v1/';

SELECT repository, kind, basis, count(*) AS records
FROM "{database}".delivery_history_snapshot
GROUP BY repository, kind, basis
ORDER BY repository, kind, basis;
