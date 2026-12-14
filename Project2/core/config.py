from psycopg import sql

# TMDB APIs
API_KEY_FILE_PATH = "./TMDB_api_token.txt"
GENRE_LIST_URL = "https://api.themoviedb.org/3/genre/movie/list"
DISCOVER_URL = "https://api.themoviedb.org/3/discover/movie"
MOVIE_DETAILS_URL = "https://api.themoviedb.org/3/movie/{}"
PERSON_DETAILS_URL = "https://api.themoviedb.org/3/person/{}"

# batches settings
BATCH_SIZE = 1000
DISCOVER_PAGE_SIZE = 20
MAX_DISCOVER_PAGES = 500
MAX_CONCURRENT_REQUESTS = 16
MAX_CAST_PER_MOVIE = 8
PEOPLE_CHUNK_SIZE = 500

# targeted recent Chinese movies crawl
CHINESE_MAX_MOVIES = 1000
CHINESE_MAX_DISCOVER_PAGES = 100
CHINESE_DISCOVER_PARAMS = {
    "sort_by": "popularity.desc",
    "with_origin_country": "CN",
    "primary_release_date.gte": "2020-01-01",
}

# data base settings
EMBEDDING_MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"
DATABASE_NAME = "db_principles_project2"
DEFAULT_USER_NAME = "admin"
PSYCOPG_CONNECTION_INFO = f"dbname={DATABASE_NAME} user={DEFAULT_USER_NAME}"

# natural language query
QUERY_USER_NAME = "query_user"  # for natural language query
PSYCOPG_QUERY_ONLY_CONNECTION_INFO = f"dbname={DATABASE_NAME} user={QUERY_USER_NAME}"
OPENAI_API_KEY_FILE_PATH = "./OpenAI_api_key.txt"

SCHEMA_NAME = "public"
DATABASE_INIT = sql.SQL(f"""
CREATE SCHEMA public;
CREATE EXTENSION vector;

CREATE TABLE movies (
    movie_id int PRIMARY KEY,
    title varchar NOT NULL,
    release_year int,
    summary varchar,
    country_code char(2),
    source varchar NOT NULL,
    external_id varchar NOT NULL,
    embedding vector(1024),
    UNIQUE (source, external_id)
);

CREATE TABLE genres (
    genre_id int PRIMARY KEY,
    genre_name varchar NOT NULL
);

CREATE TABLE movie_genres (
    movie_id int,
    genre_id int,
    PRIMARY KEY (movie_id, genre_id)
);

CREATE TABLE people (
    person_id int PRIMARY KEY,
    name varchar NOT NULL,
    born int,
    died int,
    CHECK (born IS NULL OR died IS NULL OR died >= born)
);

CREATE TABLE credits (
    movie_id int,
    person_id int,
    role char(1) CHECK (role IN ('A', 'D')),
    PRIMARY KEY (movie_id, person_id, role)
);

CREATE TABLE countries (
    country_code char(2) PRIMARY KEY,
    country_name varchar NOT NULL,
    continent varchar(20) NOT NULL
);

CREATE TABLE users (
    user_id int PRIMARY KEY,
    user_name varchar NOT NULL
);

CREATE TABLE user_feedback (
    user_id int,
    movie_id int,
    liked bool NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);

CREATE USER {QUERY_USER_NAME};
GRANT CONNECT ON DATABASE db_principles_project2 TO {QUERY_USER_NAME};
GRANT USAGE ON SCHEMA public TO {QUERY_USER_NAME};
GRANT SELECT ON ALL TABLES IN SCHEMA public TO {QUERY_USER_NAME};

INSERT INTO countries VALUES ('dz', 'Algeria', 'AFRICA');
INSERT INTO countries VALUES ('ao', 'Angola', 'AFRICA');
INSERT INTO countries VALUES ('bj', 'Benin', 'AFRICA');
INSERT INTO countries VALUES ('bw', 'Botswana', 'AFRICA');
INSERT INTO countries VALUES ('bf', 'Burkina Faso', 'AFRICA');
INSERT INTO countries VALUES ('bi', 'Burundi', 'AFRICA');
INSERT INTO countries VALUES ('cm', 'Cameroon', 'AFRICA');
INSERT INTO countries VALUES ('cf', 'Central African Republic', 'AFRICA');
INSERT INTO countries VALUES ('td', 'Chad', 'AFRICA');
INSERT INTO countries VALUES ('km', 'Comoros', 'AFRICA');
INSERT INTO countries VALUES ('cg', 'Congo Brazzaville', 'AFRICA');
INSERT INTO countries VALUES ('cd', 'Congo Kinshasa', 'AFRICA');
INSERT INTO countries VALUES ('ci', 'Cote d''Ivoire', 'AFRICA');
INSERT INTO countries VALUES ('dj', 'Djibouti', 'AFRICA');
INSERT INTO countries VALUES ('eg', 'Egypt', 'AFRICA');
INSERT INTO countries VALUES ('gq', 'Equatorial Guinea', 'AFRICA');
INSERT INTO countries VALUES ('er', 'Eritrea', 'AFRICA');
INSERT INTO countries VALUES ('et', 'Ethiopia', 'AFRICA');
INSERT INTO countries VALUES ('ga', 'Gabon', 'AFRICA');
INSERT INTO countries VALUES ('gm', 'Gambia', 'AFRICA');
INSERT INTO countries VALUES ('gh', 'Ghana', 'AFRICA');
INSERT INTO countries VALUES ('gn', 'Guinea', 'AFRICA');
INSERT INTO countries VALUES ('gw', 'Guinea-Bissau', 'AFRICA');
INSERT INTO countries VALUES ('ke', 'Kenya', 'AFRICA');
INSERT INTO countries VALUES ('ls', 'Lesotho', 'AFRICA');
INSERT INTO countries VALUES ('lr', 'Liberia', 'AFRICA');
INSERT INTO countries VALUES ('ly', 'Libya', 'AFRICA');
INSERT INTO countries VALUES ('mg', 'Madagascar', 'AFRICA');
INSERT INTO countries VALUES ('mw', 'Malawi', 'AFRICA');
INSERT INTO countries VALUES ('ml', 'Mali', 'AFRICA');
INSERT INTO countries VALUES ('mr', 'Mauritania', 'AFRICA');
INSERT INTO countries VALUES ('mu', 'Mauritius', 'AFRICA');
INSERT INTO countries VALUES ('ma', 'Morocco', 'AFRICA');
INSERT INTO countries VALUES ('mz', 'Mozambique', 'AFRICA');
INSERT INTO countries VALUES ('na', 'Namibia', 'AFRICA');
INSERT INTO countries VALUES ('ne', 'Niger', 'AFRICA');
INSERT INTO countries VALUES ('ng', 'Nigeria', 'AFRICA');
INSERT INTO countries VALUES ('rw', 'Rwanda', 'AFRICA');
INSERT INTO countries VALUES ('sn', 'Senegal', 'AFRICA');
INSERT INTO countries VALUES ('sc', 'Seychelles', 'AFRICA');
INSERT INTO countries VALUES ('sl', 'Sierra Leone', 'AFRICA');
INSERT INTO countries VALUES ('so', 'Somalia', 'AFRICA');
INSERT INTO countries VALUES ('za', 'South Africa', 'AFRICA');
INSERT INTO countries VALUES ('ss', 'South Sudan', 'AFRICA');
INSERT INTO countries VALUES ('sd', 'Sudan', 'AFRICA');
INSERT INTO countries VALUES ('sz', 'Swaziland', 'AFRICA');
INSERT INTO countries VALUES ('tz', 'Tanzania', 'AFRICA');
INSERT INTO countries VALUES ('tg', 'Togo', 'AFRICA');
INSERT INTO countries VALUES ('tn', 'Tunisia', 'AFRICA');
INSERT INTO countries VALUES ('ug', 'Uganda', 'AFRICA');
INSERT INTO countries VALUES ('zm', 'Zambia', 'AFRICA');
INSERT INTO countries VALUES ('zw', 'Zimbabwe', 'AFRICA');
INSERT INTO countries VALUES ('ar', 'Argentina', 'AMERICA');
INSERT INTO countries VALUES ('bs', 'Bahamas', 'AMERICA');
INSERT INTO countries VALUES ('bb', 'Barbados', 'AMERICA');
INSERT INTO countries VALUES ('bz', 'Belize', 'AMERICA');
INSERT INTO countries VALUES ('bm', 'Bermuda', 'AMERICA');
INSERT INTO countries VALUES ('bo', 'Bolivia', 'AMERICA');
INSERT INTO countries VALUES ('br', 'Brazil', 'AMERICA');
INSERT INTO countries VALUES ('ca', 'Canada', 'AMERICA');
INSERT INTO countries VALUES ('cl', 'Chile', 'AMERICA');
INSERT INTO countries VALUES ('co', 'Colombia', 'AMERICA');
INSERT INTO countries VALUES ('cr', 'Costa Rica', 'AMERICA');
INSERT INTO countries VALUES ('cu', 'Cuba', 'AMERICA');
INSERT INTO countries VALUES ('dm', 'Dominica', 'AMERICA');
INSERT INTO countries VALUES ('do', 'Dominican Republic', 'AMERICA');
INSERT INTO countries VALUES ('ec', 'Ecuador', 'AMERICA');
INSERT INTO countries VALUES ('sv', 'El Salvador', 'AMERICA');
INSERT INTO countries VALUES ('gd', 'Grenada', 'AMERICA');
INSERT INTO countries VALUES ('gt', 'Guatemala', 'AMERICA');
INSERT INTO countries VALUES ('gy', 'Guyana', 'AMERICA');
INSERT INTO countries VALUES ('ht', 'Haiti', 'AMERICA');
INSERT INTO countries VALUES ('hn', 'Honduras', 'AMERICA');
INSERT INTO countries VALUES ('jm', 'Jamaica', 'AMERICA');
INSERT INTO countries VALUES ('mx', 'Mexico', 'AMERICA');
INSERT INTO countries VALUES ('ni', 'Nicaragua', 'AMERICA');
INSERT INTO countries VALUES ('pa', 'Panama', 'AMERICA');
INSERT INTO countries VALUES ('py', 'Paraguay', 'AMERICA');
INSERT INTO countries VALUES ('pe', 'Peru', 'AMERICA');
INSERT INTO countries VALUES ('pr', 'Puerto Rico', 'AMERICA');
INSERT INTO countries VALUES ('sr', 'Suriname', 'AMERICA');
INSERT INTO countries VALUES ('tt', 'Trinidad and Tobago', 'AMERICA');
INSERT INTO countries VALUES ('us', 'United States', 'AMERICA');
INSERT INTO countries VALUES ('uy', 'Uruguay', 'AMERICA');
INSERT INTO countries VALUES ('ve', 'Venezuela', 'AMERICA');
INSERT INTO countries VALUES ('af', 'Afghanistan', 'ASIA');
INSERT INTO countries VALUES ('am', 'Armenia', 'ASIA');
INSERT INTO countries VALUES ('az', 'Azerbaijan', 'ASIA');
INSERT INTO countries VALUES ('bh', 'Bahrain', 'ASIA');
INSERT INTO countries VALUES ('bd', 'Bangladesh', 'ASIA');
INSERT INTO countries VALUES ('bt', 'Bhutan', 'ASIA');
INSERT INTO countries VALUES ('bn', 'Brunei', 'ASIA');
INSERT INTO countries VALUES ('kh', 'Cambodia', 'ASIA');
INSERT INTO countries VALUES ('cn', 'China', 'ASIA');
INSERT INTO countries VALUES ('ge', 'Georgia', 'ASIA');
INSERT INTO countries VALUES ('hk', 'Hong Kong', 'ASIA');
INSERT INTO countries VALUES ('in', 'India', 'ASIA');
INSERT INTO countries VALUES ('id', 'Indonesia', 'ASIA');
INSERT INTO countries VALUES ('ir', 'Iran', 'ASIA');
INSERT INTO countries VALUES ('iq', 'Iraq', 'ASIA');
INSERT INTO countries VALUES ('il', 'Israel', 'ASIA');
INSERT INTO countries VALUES ('jp', 'Japan', 'ASIA');
INSERT INTO countries VALUES ('jo', 'Jordan', 'ASIA');
INSERT INTO countries VALUES ('kz', 'Kazakhstan', 'ASIA');
INSERT INTO countries VALUES ('kw', 'Kuwait', 'ASIA');
INSERT INTO countries VALUES ('kg', 'Kyrgyzstan', 'ASIA');
INSERT INTO countries VALUES ('la', 'Laos', 'ASIA');
INSERT INTO countries VALUES ('lb', 'Lebanon', 'ASIA');
INSERT INTO countries VALUES ('my', 'Malaysia', 'ASIA');
INSERT INTO countries VALUES ('mv', 'Maldives', 'ASIA');
INSERT INTO countries VALUES ('mn', 'Mongolia', 'ASIA');
INSERT INTO countries VALUES ('mm', 'Myanmar', 'ASIA');
INSERT INTO countries VALUES ('np', 'Nepal', 'ASIA');
INSERT INTO countries VALUES ('kp', 'North Korea', 'ASIA');
INSERT INTO countries VALUES ('om', 'Oman', 'ASIA');
INSERT INTO countries VALUES ('pk', 'Pakistan', 'ASIA');
INSERT INTO countries VALUES ('ph', 'Philippines', 'ASIA');
INSERT INTO countries VALUES ('qa', 'Qatar', 'ASIA');
INSERT INTO countries VALUES ('sa', 'Saudi Arabia', 'ASIA');
INSERT INTO countries VALUES ('sg', 'Singapore', 'ASIA');
INSERT INTO countries VALUES ('kr', 'South Korea', 'ASIA');
INSERT INTO countries VALUES ('lk', 'Sri Lanka', 'ASIA');
INSERT INTO countries VALUES ('sy', 'Syria', 'ASIA');
INSERT INTO countries VALUES ('tw', 'Taiwan', 'ASIA');
INSERT INTO countries VALUES ('tj', 'Tajikistan', 'ASIA');
INSERT INTO countries VALUES ('th', 'Thailand', 'ASIA');
INSERT INTO countries VALUES ('tl', 'Timor-Leste', 'ASIA');
INSERT INTO countries VALUES ('tr', 'Turkey', 'ASIA');
INSERT INTO countries VALUES ('tm', 'Turkmenistan', 'ASIA');
INSERT INTO countries VALUES ('ae', 'United Arab Emirates', 'ASIA');
INSERT INTO countries VALUES ('uz', 'Uzbekistan', 'ASIA');
INSERT INTO countries VALUES ('vn', 'Vietnam', 'ASIA');
INSERT INTO countries VALUES ('ye', 'Yemen', 'ASIA');
INSERT INTO countries VALUES ('al', 'Albania', 'EUROPE');
INSERT INTO countries VALUES ('at', 'Austria', 'EUROPE');
INSERT INTO countries VALUES ('by', 'Belarus', 'EUROPE');
INSERT INTO countries VALUES ('be', 'Belgium', 'EUROPE');
INSERT INTO countries VALUES ('ba', 'Bosnia and Herzegovina', 'EUROPE');
INSERT INTO countries VALUES ('bg', 'Bulgaria', 'EUROPE');
INSERT INTO countries VALUES ('hr', 'Croatia', 'EUROPE');
INSERT INTO countries VALUES ('cy', 'Cyprus', 'EUROPE');
INSERT INTO countries VALUES ('cz', 'Czech Republic', 'EUROPE');
INSERT INTO countries VALUES ('dk', 'Denmark', 'EUROPE');
INSERT INTO countries VALUES ('ee', 'Estonia', 'EUROPE');
INSERT INTO countries VALUES ('fi', 'Finland', 'EUROPE');
INSERT INTO countries VALUES ('fr', 'France', 'EUROPE');
INSERT INTO countries VALUES ('de', 'Germany', 'EUROPE');
INSERT INTO countries VALUES ('gr', 'Greece', 'EUROPE');
INSERT INTO countries VALUES ('hu', 'Hungary', 'EUROPE');
INSERT INTO countries VALUES ('is', 'Iceland', 'EUROPE');
INSERT INTO countries VALUES ('ie', 'Ireland', 'EUROPE');
INSERT INTO countries VALUES ('it', 'Italy', 'EUROPE');
INSERT INTO countries VALUES ('lv', 'Latvia', 'EUROPE');
INSERT INTO countries VALUES ('lt', 'Lithuania', 'EUROPE');
INSERT INTO countries VALUES ('lu', 'Luxembourg', 'EUROPE');
INSERT INTO countries VALUES ('mk', 'Macedonia', 'EUROPE');
INSERT INTO countries VALUES ('mt', 'Malta', 'EUROPE');
INSERT INTO countries VALUES ('md', 'Moldova', 'EUROPE');
INSERT INTO countries VALUES ('me', 'Montenegro', 'EUROPE');
INSERT INTO countries VALUES ('nl', 'Netherlands', 'EUROPE');
INSERT INTO countries VALUES ('no', 'Norway', 'EUROPE');
INSERT INTO countries VALUES ('pl', 'Poland', 'EUROPE');
INSERT INTO countries VALUES ('pt', 'Portugal', 'EUROPE');
INSERT INTO countries VALUES ('ro', 'Romania', 'EUROPE');
INSERT INTO countries VALUES ('ru', 'Russia', 'EUROPE');
INSERT INTO countries VALUES ('rs', 'Serbia', 'EUROPE');
INSERT INTO countries VALUES ('sk', 'Slovakia', 'EUROPE');
INSERT INTO countries VALUES ('si', 'Slovenia', 'EUROPE');
INSERT INTO countries VALUES ('sp', 'Spain', 'EUROPE');
INSERT INTO countries VALUES ('se', 'Sweden', 'EUROPE');
INSERT INTO countries VALUES ('ch', 'Switzerland', 'EUROPE');
INSERT INTO countries VALUES ('ua', 'Ukraine', 'EUROPE');
INSERT INTO countries VALUES ('gb', 'United Kingdom', 'EUROPE');
INSERT INTO countries VALUES ('au', 'Australia', 'OCEANIA');
INSERT INTO countries VALUES ('ck', 'Cook Islands', 'OCEANIA');
INSERT INTO countries VALUES ('fj', 'Fiji', 'OCEANIA');
INSERT INTO countries VALUES ('fm', 'Micronesia', 'OCEANIA');
INSERT INTO countries VALUES ('nz', 'New Zealand', 'OCEANIA');
INSERT INTO countries VALUES ('pg', 'Papua New Guinea', 'OCEANIA');
INSERT INTO countries VALUES ('ws', 'Samoa', 'OCEANIA');
INSERT INTO countries VALUES ('sb', 'Solomon Islands', 'OCEANIA');
INSERT INTO countries VALUES ('tk', 'Tokelau', 'OCEANIA');
INSERT INTO countries VALUES ('to', 'Tonga', 'OCEANIA');
INSERT INTO countries VALUES ('tv', 'Tuvalu', 'OCEANIA');
INSERT INTO countries VALUES ('vu', 'Vanuatu', 'OCEANIA');
""")
