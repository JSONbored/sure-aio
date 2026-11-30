# Statements for closed (disabled) accounts. Sure reconciles a closed account's statement like any
# other (AccountStatement#reconciliation_status reads the account's balances whatever its status),
# but three paths only see draft and active accounts:
#
# - AccountStatementsController lists Current.user.accessible_accounts.visible in the upload and
#   link pickers (index, show, and the failed-update render), so a closed account can't be chosen;
# - AccountStatement::AccountMatcher scores only family.accounts.visible, so a closed account's
#   statement is never suggested to it;
# - AccountStatement::Coverage expects a statement for every month up to last month, so a closed
#   account shows every month since it closed as missing.
#
# This overlay lists Account.historical (draft, active, disabled; pending_deletion stays out) in
# the pickers; lets the matcher fall back to closed accounts only when no open account clears the
# minimum confidence (open accounts still win, and a tie still refuses to guess); and ends a
# closed account's expected months at its last transaction or statement.
module SureAioAlphaClosedAccountStatements
  PICKER_ACTIONS = %w[index show update].freeze

  module Controller
    def render(*args, **kwargs, &block)
      if instance_variable_defined?(:@accounts) && PICKER_ACTIONS.include?(action_name)
        @accounts = Current.user.accessible_accounts.historical.alphabetically
      end
      super
    end
  end

  module Matcher
    def best_match(family:, institution_hint: nil, account_name_hint: nil, account_last4_hint: nil, currency: nil, exclude_account_ids: [])
      found = super
      return found if found || family.blank?

      hints = {
        institution_hint: normalize_hint(institution_hint),
        account_name_hint: normalize_hint(account_name_hint),
        account_last4_hint: normalize_hint(account_last4_hint),
        currency: currency
      }
      return nil if hints.values_at(:institution_hint, :account_name_hint, :account_last4_hint).all?(&:blank?)

      excluded = Array.wrap(exclude_account_ids).compact
      score = ->(account) { confidence_for(account, **hints) }
      # An open account that cleared the minimum (a tie super refused) keeps the decision with the
      # open accounts: never hand the statement to a closed one instead.
      return nil if family.accounts.visible.any? { |account| !excluded.include?(account.id) && score.(account) >= self::MINIMUM_CONFIDENCE }

      ranked = family.accounts.where(status: "disabled").to_a.filter_map do |account|
        next if excluded.include?(account.id)

        confidence = score.(account)
        next if confidence < self::MINIMUM_CONFIDENCE

        self::Match.new(account: account, confidence: confidence.round(4))
      end.sort_by { |match| -match.confidence }

      return nil if ranked.empty?
      return nil if ranked.length > 1 && ranked[1].confidence == ranked[0].confidence

      ranked.first
    end
  end

  module Coverage
    def for_year(account, year)
      end_month = closed_expected_end_month(account)
      return super unless end_month

      start_month = default_expected_start_month(account, fallback_end_month: end_month)
      available_years = years_between(start_month, end_month)
      selected_year = resolve_year_value(year, available_years)

      new(
        account,
        start_month: Date.new(selected_year, 1, 1),
        end_month: Date.new(selected_year, 12, 1),
        expected_start_month: start_month,
        expected_end_month: end_month,
        selected_year: selected_year,
        available_years: available_years
      )
    end

    def years_for(account)
      end_month = closed_expected_end_month(account)
      return super unless end_month

      years_between(default_expected_start_month(account, fallback_end_month: end_month), end_month)
    end

    # A closed account's statements stop with its activity: its last transaction or the end of its
    # last statement, never later than the month upstream would expect.
    def closed_expected_end_month(account)
      return nil unless account.status.to_s == "disabled"

      last = [
        account.entries.where(entryable_type: "Transaction").maximum(:date),
        account.account_statements.where.not(period_end_on: nil).maximum(:period_end_on)
      ].compact.max
      return nil unless last

      [last.to_date.beginning_of_month, default_expected_end_month].min
    end
  end
end

Rails.application.config.to_prepare do
  unless AccountStatementsController < SureAioAlphaClosedAccountStatements::Controller
    AccountStatementsController.prepend(SureAioAlphaClosedAccountStatements::Controller)
  end
  unless AccountStatement::AccountMatcher.singleton_class < SureAioAlphaClosedAccountStatements::Matcher
    AccountStatement::AccountMatcher.singleton_class.prepend(SureAioAlphaClosedAccountStatements::Matcher)
  end
  unless AccountStatement::Coverage.singleton_class < SureAioAlphaClosedAccountStatements::Coverage
    AccountStatement::Coverage.singleton_class.prepend(SureAioAlphaClosedAccountStatements::Coverage)
  end
end
