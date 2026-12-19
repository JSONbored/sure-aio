# frozen_string_literal: true

# Sure builds one route per AI feature from its environment (Ai::LegacyEnvConfig), and every
# feature but chat runs on one model (OPENAI_MODEL): categorization, merchant detection and
# enhancement, bill-setup suggestions and PDF import alike. A local OpenAI-compatible router that
# holds one chat model at a time then swaps models whenever the vision model PDF import needs also
# serves a text job, stalling every other consumer of the router.
#
# The AIO template already exposes CATEGORIZATION_MODEL and CHAT_MODEL; this overlay honours them:
#
# - CATEGORIZATION_MODEL serves the categorize, shadow_categorize, detect_merchants,
#   enhance_merchants and bill_setup routes on the OpenAI-compatible endpoint, as a text model (no
#   vision or documents capability);
# - CHAT_MODEL is the default model of new chats (a custom endpoint supports any model name);
# - OPENAI_MODEL keeps serving everything else, PDF import (vision) included.
#
# Unset variables leave upstream's behaviour unchanged.
module SureAioAlphaAiJobModels
  module TextRoutes
    FEATURES = %i[categorize shadow_categorize detect_merchants enhance_merchants bill_setup].freeze
    ENDPOINTS = %w[openai openai_compatible].freeze
    TEXT_ONLY = %w[vision documents].freeze

    private
      def route_list(feature, models)
        name = ENV["CATEGORIZATION_MODEL"].presence
        return super unless name && FEATURES.include?(feature.to_sym)

        super(feature, models.map { |model| sure_aio_text_model(model, name) })
      end

      def sure_aio_text_model(model, name)
        return model unless ENDPOINTS.include?(model.endpoint&.name.to_s)

        model.with(name: name, capabilities: model.capabilities - TEXT_ONLY)
      end
  end

  module ChatDefault
    def default_model
      ENV["CHAT_MODEL"].presence || super
    end
  end
end

Rails.application.config.to_prepare do
  unless Ai::LegacyEnvConfig < SureAioAlphaAiJobModels::TextRoutes
    Ai::LegacyEnvConfig.prepend(SureAioAlphaAiJobModels::TextRoutes)
  end
  Chat.singleton_class.prepend(SureAioAlphaAiJobModels::ChatDefault) unless Chat.singleton_class < SureAioAlphaAiJobModels::ChatDefault
end
