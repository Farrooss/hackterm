# Homebrew formula for a personal tap. Copy it to Formula/hackterm.rb in a repo
# named Farrooss/homebrew-tap; users then run `brew install farrooss/tap/hackterm`.
class Hackterm < Formula
  include Language::Python::Shebang

  desc "Fake hacking screen for your terminal, like the ones in movies"
  homepage "https://github.com/Farrooss/hackterm"
  url "https://github.com/Farrooss/hackterm/archive/refs/tags/v0.0.6.tar.gz"
  sha256 "d7416972e88a2820a8f15a4407b73eb65f20d52fae52561d97a4684513f7ea38"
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
