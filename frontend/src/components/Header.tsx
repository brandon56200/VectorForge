import { Github } from 'lucide-react';

const Header = () => {
  return (
    <header className="bg-gradient-to-br from-blue-600 to-blue-700 text-white py-8 text-center">
      <div className="header-content">
        <h1 className="flex items-center justify-center gap-4 text-4xl font-bold mb-2">
          <Github className="icon" />
          VectorForge
        </h1>
        <p className="text-lg opacity-90">AI-Powered Changelog Generator</p>
      </div>
    </header>
  );
};

export default Header;
