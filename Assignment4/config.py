TABLE_NAME = "movie_summary"
PSYCOPG_CONNECTION_INFO = "dbname=db_principles_assignment4 user=admin"
MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"
EMBEDDING_INSTRUCTION = (
    "Given a movie plot summary, retrieve other movie plot "
    "summaries that are similar in overall storyline, "
    "character relationships, central conflicts, and themes."
)
EMBEDDING_BATCH_SIZE = 64

API_KEY_FILE_PATH = "./TMDB_api_token.txt"
