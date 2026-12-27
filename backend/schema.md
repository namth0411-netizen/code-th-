# MovieLens 100K

```mermaid
erDiagram
    USERS ||--o{ RATINGS : submits
    MOVIES ||--o{ RATINGS : receives
    USERS {
        int user_id PK
    }
    MOVIES {
        int movie_id PK
        string title
        string genres
        string poster_url
    }
    RATINGS {
        int user_id PK,FK
        int movie_id PK,FK
        int rating
        int rated_at
        string source
    }
```
