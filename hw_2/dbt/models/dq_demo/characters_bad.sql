select
    id,
    name,
    status
from {{ source('dq', 'bad_rows') }}
