# frozen_string_literal: true

# Exercise provider payload handling without network or exchange credentials.
raise "Missing overlay" unless KrakenAccount::Processor < SureAioAlphaKrakenPositions

day = Date.current
now = Time.current
row = { "time" => now.to_i, "refid" => "fill", "asset" => "USDC", "balance" => "0",
        "fee" => "0", "amount" => "-7", "type" => "trade", "subtype" => "tradespot" }
snapshot = { "balances" => { "USDC" => { "balance" => "0" } }, "assets" => [], "fetched_at" => now.iso8601 }
history = { "ledgers" => { "l" => row } }
position = Struct.new(:account_id, :account_provider_id, :date, :security, :external_id, :qty, :amount, :updated_at,
                      :security_id, :security_locked?) do
  def with_lock
    yield
  end

  def update!(qty:, amount:)
    self.qty = qty
    self.amount = amount
  end
end.new(1, 2, day, Struct.new(:ticker).new("CRYPTO:USDC"), "kraken_USDC_spot_#{day}", 7, 7, now - 60, 3, false)
trade = Struct.new(:qty, :security_id).new(-7, 3)
entry = Struct.new(:entryable, :excluded?).new(trade, false)
scope = Class.new(Array) do
  def where(*) = self
  def includes(*) = self
  def limit(*) = self
end
account = Struct.new(:id, :holdings, :entries, :accountable_type).new(1, scope.new([position]), scope.new([entry]), "Crypto")
provider = Struct.new(:id, :updated_at, :account_provider, :current_account, :raw_payload, :raw_transactions_payload) do
  def self.where(**) = self
  def self.exists? = true
  def persisted? = true
  def changed? = false
end.new(2, now, Struct.new(:id).new(2), account, snapshot, history)
processor = KrakenAccount::Processor.new(provider)
{ "PAXG/USDC" => %w[PAXG USDC], "TAOUSD" => %w[TAO USD] }.each do |pair, expected|
  raise pair unless processor.send(:infer_pair_symbols, pair, { "pair" => pair }) == expected
end

[ {}, { "USDC" => {} }, { "USDC" => { "balance" => "invalid" } },
  { "USDC" => { "balance" => "0" }, "USDC.B" => { "balance" => "1" } } ].each do |balances|
  provider.raw_payload = snapshot.merge("balances" => balances)
  processor.send(:reconcile_closed_spot_sales)
  raise "Unconfirmed zero" unless position.qty == 7
end
provider.raw_payload = snapshot
position[:security_locked?] = true
processor.send(:reconcile_closed_spot_sales)
raise "Overrode lock" unless position.qty == 7
position[:security_locked?] = false
trade.qty = -6
processor.send(:reconcile_closed_spot_sales)
raise "Inconsistent trade" unless position.qty == 7
trade.qty = -7
2.times { processor.send(:reconcile_closed_spot_sales) }
raise "Stale position" unless position.qty.zero? && position.amount.zero?
puts "Kraken sale and pair verified"
