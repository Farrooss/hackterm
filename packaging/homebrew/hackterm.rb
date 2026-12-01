# Homebrew formula for a personal tap. Copy it to Formula/hackterm.rb in a repo
# named Farrooss/homebrew-tap; users then run `brew install farrooss/tap/hackterm`.
class Hackterm < Formula
  include Language::Python::Shebang

  desc "Fake hacking screen for your terminal, like the ones in movies"
  homepage "https://github.com/Farrooss/hackterm"
  url "https://github.com/Farrooss/hackterm/archive/refs/tags/v0.0.5.tar.gz"
  sha256 "1e78a6b293a34649f94b9fe3778d2e673a61251b6f59b1aeb37f1da3e7831cb9"
  license "MIT"

  depends_on "python@3.14"

  def install
    rewrite_shebang detected_python_shebang, "hackterm.py"
    bin.install "hackterm.py" => "hackterm"
    man1.install "hackterm.1"
  end

  test do
    assert_equal "hackterm #{version}", shell_output("#{bin}/hackterm --version").strip
  end
end
