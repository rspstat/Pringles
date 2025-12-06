-- Create room_analysis table to persist analysis results per chat room
CREATE TABLE IF NOT EXISTS room_analysis (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  room_id UUID NOT NULL UNIQUE,
  analysis_data JSONB NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  
  -- Foreign key to chat_rooms
  CONSTRAINT fk_room FOREIGN KEY (room_id) REFERENCES chat_rooms(id) ON DELETE CASCADE
);

-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_room_analysis_room_id ON room_analysis(room_id);

-- Enable Row Level Security
ALTER TABLE room_analysis ENABLE ROW LEVEL SECURITY;

-- Allow public access (adjust based on your auth needs)
CREATE POLICY "Allow public read access" ON room_analysis
  FOR SELECT USING (true);

CREATE POLICY "Allow public insert" ON room_analysis
  FOR INSERT WITH CHECK (true);

CREATE POLICY "Allow public update" ON room_analysis
  FOR UPDATE USING (true);

CREATE POLICY "Allow public delete" ON room_analysis
  FOR DELETE USING (true);

-- Create trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_room_analysis_timestamp()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_room_analysis_timestamp
BEFORE UPDATE ON room_analysis
FOR EACH ROW
EXECUTE FUNCTION update_room_analysis_timestamp();
