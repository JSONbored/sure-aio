# frozen_string_literal: true

# Sure reads a PDF's text layer page by page (DocumentFile#text_pages) and
# counts a page as text when String#strip leaves anything. A scanned page's
# text layer often holds nothing but zero-width characters (U+200B, U+2060,
# U+FEFF), which neither strip nor blank? treats as whitespace, so an
# image-only statement counted as having a text layer: :auto read its empty
# text instead of rendering the pages for the vision model.
#
# A page whose text is only whitespace and zero-width characters reads as ""
# here, so text_layer? is false for such a scan and a mixed PDF reports those
# pages as blank.
module SureAioAlphaPdfVisionFallback
  BLANK = /\A[[:space:]\u200B\u2060\uFEFF]*\z/

  def text_pages
    super.map { |text| sure_aio_blank_page?(text) ? "" : text }
  end

  private
    def sure_aio_blank_page?(text)
      text.is_a?(String) && text.match?(BLANK)
    rescue ArgumentError, Encoding::CompatibilityError
      false
    end
end

Rails.application.config.to_prepare do
  DocumentFile.prepend(SureAioAlphaPdfVisionFallback) unless DocumentFile < SureAioAlphaPdfVisionFallback
end
