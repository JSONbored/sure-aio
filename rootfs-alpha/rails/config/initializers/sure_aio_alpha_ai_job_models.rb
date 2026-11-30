# Sure sends every AI job to one model (ENV OPENAI_MODEL, else Setting.openai_model): a new chat's
# default, categorization, merchant detection, bill-setup suggestions and PDF processing. A local
# OpenAI-compatible router that holds one chat model at a time then swaps models whenever a vision
# model serves a text job, stalling every other consumer of the router.
#
# The AIO template already exposes CATEGORIZATION_MODEL and CHAT_MODEL; this overlay honours them:
#
# - CATEGORIZATION_MODEL serves auto_categorize, auto_detect_merchants, enhance_provider_merchants and
#   suggest_bill_setup whenever the caller passes no model;
# - CHAT_MODEL is the default model of new chats (a custom endpoint supports any model name);
# - OPENAI_MODEL keeps serving everything else, PDF processing (vision) included.
#
# Unset variables leave upstream's behaviour unchanged.
module SureAioAlphaAiJobModels
  TEXT_JOBS = %i[auto_categorize auto_detect_merchants enhance_provider_merchants suggest_bill_setup].freeze

  module TextJobs
    TEXT_JOBS.each do |job|
      define_method(job) do |*args, **kwargs, &block|
        routed = ENV["CATEGORIZATION_MODEL"].presence
        kwargs[:model] = routed if routed && kwargs[:model].blank?
        super(*args, **kwargs, &block)
      end
    end
  end

  module ChatDefault
    def default_model
      ENV["CHAT_MODEL"].presence || super
    end
  end
end

Rails.application.config.to_prepare do
  Provider::Openai.prepend(SureAioAlphaAiJobModels::TextJobs) unless Provider::Openai < SureAioAlphaAiJobModels::TextJobs
  Chat.singleton_class.prepend(SureAioAlphaAiJobModels::ChatDefault) unless Chat.singleton_class < SureAioAlphaAiJobModels::ChatDefault
end
