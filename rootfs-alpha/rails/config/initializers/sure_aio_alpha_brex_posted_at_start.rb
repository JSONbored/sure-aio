# frozen_string_literal: true

# Brex's transaction endpoints accept posted_at_start only as a date-time with no
# zone designator: "2025-09-01T00:00:00" returns 200, while "...Z", "...+00:00"
# and "....000Z" all return 400 Bad request. Upstream sends time.utc.iso8601
# ("...Z"), so every cash and card transaction request failed and a Brex sync
# imported accounts but no transactions. Send the same UTC instant without the
# designator.
module SureAioAlphaBrexPostedAtStart
  private
    def rfc3339_start_date(start_date)
      super.delete_suffix("Z")
    end
end

Rails.application.config.to_prepare do
  unless Provider::Brex < SureAioAlphaBrexPostedAtStart
    Provider::Brex.prepend(SureAioAlphaBrexPostedAtStart)
  end
end
