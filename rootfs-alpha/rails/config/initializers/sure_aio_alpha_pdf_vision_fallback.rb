# Sure's PDF summarizer joins a "--- Page N ---" marker to every page's text, so
# a scanned PDF whose pages hold no text still yields a non-blank string. The
# :auto mode falls back to the vision model only when extraction is blank, so
# an image-only statement was summarized from its page markers alone. Treat
# markers with no page text as no text, so :auto renders the pages for vision.
module SureAioAlphaPdfVisionFallback
  PAGE_MARKER = /^--- Page \d+ ---$/

  private
    def extract_text_from_pdf
      text = super
      return nil if text.nil? || text.gsub(PAGE_MARKER, "").strip.empty?

      text
    end
end

Rails.application.config.to_prepare do
  unless Provider::Openai::PdfProcessor < SureAioAlphaPdfVisionFallback
    Provider::Openai::PdfProcessor.prepend(SureAioAlphaPdfVisionFallback)
  end
end
