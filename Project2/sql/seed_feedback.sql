-- Clear existing feedback and user records first
DELETE FROM user_feedback;
DELETE FROM users;

-- Sample users covering mixed, positive-only, negative-only, Chinese-movie, and cold-start cases
INSERT INTO users (user_id, user_name) VALUES
    (1, 'alice'),
    (2, 'bob'),
    (3, 'charlie'),
    (4, 'diana'),
    (5, 'eve');

INSERT INTO user_feedback (user_id, movie_id, liked) VALUES
    -- alice (user 1): likes sci-fi / mind-bending; dislikes family animation / romance
    (1, 603, TRUE),      -- The Matrix
    (1, 27205, TRUE),    -- Inception
    (1, 157336, TRUE),   -- Interstellar
    (1, 18, TRUE),       -- The Fifth Element
    (1, 12, FALSE),      -- Finding Nemo
    (1, 109445, FALSE),  -- Frozen
    (1, 597, FALSE),     -- Titanic

    -- bob (user 2): positive-only (crime / thriller / drama)
    (2, 238, TRUE),      -- The Godfather
    (2, 680, TRUE),      -- Pulp Fiction
    (2, 155, TRUE),      -- The Dark Knight
    (2, 496243, TRUE),   -- Parasite

    -- charlie (user 3): negative-only (dislikes war / western)
    (3, 25, FALSE),      -- Jarhead
    (3, 28, FALSE),      -- Apocalypse Now
    (3, 33, FALSE),      -- Unforgiven

    -- diana (user 4): mixed feedback including recent Chinese sci-fi
    (4, 1231322, TRUE),  -- The Wandering Earth III
    (4, 11, TRUE),       -- Star Wars
    (4, 329, TRUE),      -- Jurassic Park
    (4, 5, FALSE),       -- Four Rooms
    (4, 27, FALSE);      -- 9 Songs

-- eve (user 5): no feedback rows (cold-start user)
