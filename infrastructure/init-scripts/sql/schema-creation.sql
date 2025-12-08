CREATE TABLE games (
                       game_id UUID PRIMARY KEY,
                       player_X_type TEXT NOT NULL,
                       player_O_type TEXT NOT NULL,
                       player_X_skill TEXT,
                       player_O_skill TEXT,
                       started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                       finished_at TIMESTAMPTZ,
                       result TEXT,
                       total_moves INT
);

CREATE TABLE moves (
                       move_id BIGSERIAL PRIMARY KEY,
                       game_id UUID REFERENCES games(game_id),
                       move_number INT NOT NULL,
                       player_mark TEXT NOT NULL,
                       player_type TEXT NOT NULL,
                       ai_skill TEXT,
                       row INT NOT NULL,
                       col INT NOT NULL,
                       state_before JSONB NOT NULL,
                       state_after JSONB NOT NULL,
                       legal_actions JSONB,
                       evaluation_value DOUBLE PRECISION,
                       created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE game_players (
                              game_id    UUID NOT NULL REFERENCES games(game_id),
                              player_id  UUID NOT NULL,
                              mark       TEXT NOT NULL,
                              PRIMARY KEY (game_id, player_id)
);