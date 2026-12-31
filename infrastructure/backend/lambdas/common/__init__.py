"""
Code shared by the parse, vectorize and visualize Lambdas.

package_lambdas.py copies this folder into every zip as the top-level package
``common``, next to ``handler.py`` and ``casefile_parser``.

- api: API Gateway (HTTP API, payload 2.0) events and JSON responses
- ddb: DynamoDB value conversion and paginated scans
- jobs: background runs tracked in a table's ``_meta#last_run`` item
- embedding_model: copies the embedding model from S3 into /tmp
- log: one-line JSON summaries for CloudWatch
"""
