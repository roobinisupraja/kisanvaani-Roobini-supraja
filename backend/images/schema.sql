CREATE TABLE IF NOT EXISTS public.crop_images (
    image_id uuid PRIMARY KEY,
    farmer_id text NOT NULL REFERENCES public.farmers(farmer_id),
    jpeg bytea NOT NULL CHECK (octet_length(jpeg) BETWEEN 1 AND 8388608),
    quality jsonb NOT NULL CHECK (jsonb_typeof(quality) = 'object'),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    UNIQUE (image_id, farmer_id)
);
CREATE INDEX IF NOT EXISTS crop_images_owner_recent ON public.crop_images(farmer_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.crop_image_analyses (
    analysis_id uuid PRIMARY KEY,
    image_id uuid NOT NULL,
    farmer_id text NOT NULL,
    assistant jsonb NOT NULL CHECK (jsonb_typeof(assistant) = 'object'),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    FOREIGN KEY (image_id, farmer_id) REFERENCES public.crop_images(image_id, farmer_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS crop_analyses_image_recent ON public.crop_image_analyses(image_id, created_at DESC);

ALTER TABLE public.crop_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crop_image_analyses ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS crop_image_owner ON public.crop_images;
CREATE POLICY crop_image_owner ON public.crop_images FOR ALL TO kisanvaani_assistant
    USING (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    WITH CHECK (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true));
DROP POLICY IF EXISTS crop_analysis_owner ON public.crop_image_analyses;
CREATE POLICY crop_analysis_owner ON public.crop_image_analyses FOR ALL TO kisanvaani_assistant
    USING (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    WITH CHECK (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true));
GRANT SELECT, INSERT ON public.crop_images, public.crop_image_analyses TO kisanvaani_assistant;
