# frozen_string_literal: true

# Provider::Mercury and Provider::Brex raised on the first 429, so a transient
# rate limit failed that account's import for the whole sync cycle. The overlay
# retries a rate-limited GET up to twice, waiting for the server's Retry-After
# (bounded to 1-30 seconds) or an exponential backoff.
module SureAioAlphaProviderRateLimitRetry
  MAX_ATTEMPTS = 3

  def get(*args, **kwargs, &block)
    attempt = 0
    loop do
      attempt += 1
      response = super
      return response unless response.respond_to?(:code) && response.code.to_i == 429 && attempt < MAX_ATTEMPTS

      retry_after = response.respond_to?(:headers) && response.headers ? response.headers["retry-after"].to_f : 0.0
      wait = [ retry_after, 2**attempt ].max.clamp(1, 30)
      Rails.logger.warn("#{name}: rate limited, retrying in #{wait}s (attempt #{attempt + 1} of #{MAX_ATTEMPTS})")
      sleep(wait)
    end
  end
end

Rails.application.config.to_prepare do
  [ Provider::Mercury, Provider::Brex ].each do |provider|
    next if provider.singleton_class < SureAioAlphaProviderRateLimitRetry

    provider.singleton_class.prepend(SureAioAlphaProviderRateLimitRetry)
  end
end
