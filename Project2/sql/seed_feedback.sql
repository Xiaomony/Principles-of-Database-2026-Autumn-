-- Reset the sample feedback so this seed file is safe to rerun.
DELETE FROM user_feedback;
DELETE FROM users;

-- Four curated preference profiles (20+ judgments each) and one cold-start user.
INSERT INTO users (user_id, user_name) VALUES
    (1, 'alice'),
    (2, 'bob'),
    (3, 'charlie'),
    (4, 'diana'),
    (5, 'eve');

-- Held-out relevant titles are listed in test_set.csv. No test movie is in
-- that user's training feedback.
INSERT INTO user_feedback (user_id, movie_id, liked) VALUES
    -- alice: 15 likes, 8 dislikes
    -- Profile: sci-fi and mind-bending stories; dislikes family animation and romance
    -- Liked movies
    (1, 603, TRUE), -- The Matrix
    (1, 27205, TRUE), -- Inception
    (1, 157336, TRUE), -- Interstellar
    (1, 18, TRUE), -- The Fifth Element
    (1, 348, TRUE), -- Alien
    (1, 78, TRUE), -- Blade Runner
    (1, 329865, TRUE), -- Arrival
    (1, 264660, TRUE), -- Ex Machina
    (1, 438631, TRUE), -- Dune
    (1, 693134, TRUE), -- Dune: Part Two
    (1, 62, TRUE), -- 2001: A Space Odyssey
    (1, 218, TRUE), -- The Terminator
    (1, 679, TRUE), -- Aliens
    (1, 286217, TRUE), -- The Martian
    (1, 137113, TRUE), -- Edge of Tomorrow
    -- Disliked movies
    (1, 12, FALSE), -- Finding Nemo
    (1, 109445, FALSE), -- Frozen
    (1, 597, FALSE), -- Titanic
    (1, 862, FALSE), -- Toy Story
    (1, 585, FALSE), -- Monsters, Inc.
    (1, 808, FALSE), -- Shrek
    (1, 771, FALSE), -- Home Alone
    (1, 14160, FALSE), -- Up

    -- bob: 20 likes, 0 dislikes
    -- Profile: crime, thriller, and drama
    -- Liked movies
    (2, 238, TRUE), -- The Godfather
    (2, 680, TRUE), -- Pulp Fiction
    (2, 155, TRUE), -- The Dark Knight
    (2, 496243, TRUE), -- Parasite
    (2, 769, TRUE), -- GoodFellas
    (2, 807, TRUE), -- Se7en
    (2, 949, TRUE), -- Heat
    (2, 1422, TRUE), -- The Departed
    (2, 274, TRUE), -- The Silence of the Lambs
    (2, 278, TRUE), -- The Shawshank Redemption
    (2, 550, TRUE), -- Fight Club
    (2, 6977, TRUE), -- No Country for Old Men
    (2, 273481, TRUE), -- Sicario
    (2, 1949, TRUE), -- Zodiac
    (2, 1213, TRUE), -- The Talented Mr. Ripley
    (2, 11324, TRUE), -- Shutter Island
    (2, 146233, TRUE), -- Prisoners
    (2, 546554, TRUE), -- Knives Out
    (2, 524, TRUE), -- Casino
    (2, 398978, TRUE), -- The Irishman

    -- charlie: 12 likes, 8 dislikes
    -- Profile: comedy, drama, and adventure; dislikes war and westerns
    -- Liked movies
    (3, 105, TRUE), -- Back to the Future
    (3, 13, TRUE), -- Forrest Gump
    (3, 37165, TRUE), -- The Truman Show
    (3, 8844, TRUE), -- Jumanji
    (3, 640, TRUE), -- Catch Me If You Can
    (3, 594, TRUE), -- The Terminal
    (3, 120467, TRUE), -- The Grand Budapest Hotel
    (3, 77338, TRUE), -- The Intouchables
    (3, 637, TRUE), -- Life Is Beautiful
    (3, 1402, TRUE), -- The Pursuit of Happyness
    (3, 14160, TRUE), -- Up
    (3, 587, TRUE), -- Big Fish
    -- Disliked movies
    (3, 25, FALSE), -- Jarhead
    (3, 28, FALSE), -- Apocalypse Now
    (3, 33, FALSE), -- Unforgiven
    (3, 857, FALSE), -- Saving Private Ryan
    (3, 600, FALSE), -- Full Metal Jacket
    (3, 792, FALSE), -- Platoon
    (3, 429, FALSE), -- The Good, the Bad and the Ugly
    (3, 5176, FALSE), -- 3:10 to Yuma

    -- diana: 13 likes, 7 dislikes
    -- Profile: Chinese and Hollywood sci-fi; dislikes erotic drama
    -- Liked movies
    (4, 1231322, TRUE), -- The Wandering Earth III
    (4, 11, TRUE), -- Star Wars
    (4, 329, TRUE), -- Jurassic Park
    (4, 535167, TRUE), -- The Wandering Earth
    (4, 842675, TRUE), -- The Wandering Earth II
    (4, 330459, TRUE), -- Rogue One: A Star Wars Story
    (4, 78, TRUE), -- Blade Runner
    (4, 329865, TRUE), -- Arrival
    (4, 438631, TRUE), -- Dune
    (4, 62, TRUE), -- 2001: A Space Odyssey
    (4, 679, TRUE), -- Aliens
    (4, 13475, TRUE), -- Star Trek
    (4, 693134, TRUE), -- Dune: Part Two
    -- Disliked movies
    (4, 5, FALSE), -- Four Rooms
    (4, 27, FALSE), -- 9 Songs
    (4, 152584, FALSE), -- Blue Is the Warmest Color
    (4, 249397, FALSE), -- Nymphomaniac: Vol. II
    (4, 345, FALSE), -- Eyes Wide Shut
    (4, 402, FALSE), -- Basic Instinct
    (4, 19173, FALSE) -- Diary of a Nymphomaniac
;

-- eve (user 5) intentionally has no feedback (cold-start user).
