import Navbar from '../components/Navbar';
import styles from './MainLayout.module.css';

function MainLayout({ children }) {
  return (
    <div className={styles.layout}>
      <Navbar />
      <main className={styles.main}>{children}</main>
      <footer className={styles.footer}>
        <div className="container">
          <p>
            AI Knowledge Assistant · RAG-Based Study &amp; Knowledge System (Phase 2)
          </p>
        </div>
      </footer>
    </div>
  );
}

export default MainLayout;
